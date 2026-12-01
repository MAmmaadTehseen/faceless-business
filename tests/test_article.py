"""Offline checks for the publishing validation boundary and retry behavior."""
import copy
import unittest
from unittest.mock import Mock, patch

from pipeline.article import assemble_body, validation_errors, write_article, pick_internal_links
from pipeline.common import Channel
from pipeline.script import strip_script_dashes


def valid_article():
    data = {
        'title': 'A Focused Explainer', 'primary_keyword': 'orbital observation methods',
        'slug': 'focused-explainer', 'meta_title': 'How Researchers Study Changing Systems',
        'meta_description': 'A focused educational explanation.', 'excerpt': 'An explanation.',
        'intro_md': ' '.join(['Introduction'] * 100),
        'quick_answer': ' '.join(['Answer'] * 35), 'key_takeaways': ['Covered fact'] * 4,
        'sections': [{'heading': name, 'body_md': 'First paragraph.\n\nContinuation paragraph.'}
                     for name in ['Mechanism', 'Measurement', 'Limitations', 'Implications']],
        'cta_md': f'Watch the embedded video.\n\nSubscribe to [Trade Winds](https://www.youtube.com/@{Channel("tradewinds").handle}).',
        'faqs': [{'question': f'What about edge case {i}?', 'answer': ' '.join(['Answer'] * 45)}
                 for i in range(5)], 'entities': [], 'self_qa': ['PASS: offline fixture'],
    }
    for section, url in zip(data['sections'], [
        'https://science.nasa.gov/example', 'https://www.ox.ac.uk/example', 'https://www.oecd.org/example',
    ]):
        section['evidence'] = {'label': 'Fact', 'text': 'Additional evidence.',
                               'source_name': url.split('/')[2], 'source_url': url}
    data['sections'][1]['body_md'] = 'INSERT_KEYWORD\n\nContinuation paragraph.'
    prefix = assemble_body(data).split('INSERT_KEYWORD')[0]
    padding = ' '.join(['Context'] * (500 - len(prefix.split())))
    data['sections'][1]['body_md'] = padding + ' ' + data['primary_keyword'] + '.\n\nContinuation paragraph.'
    return data


class ArticleChecks(unittest.TestCase):
    def test_assembly_and_validation(self):
        data = valid_article()
        body = assemble_body(data)
        self.assertEqual(validation_errors(data, body), [])
        self.assertEqual(body.count('{{YOUTUBE}}'), 1)
        self.assertIn('> **Fact**:', body)
        self.assertLess(body.index('First paragraph.'), body.index('> **Fact**:'))
        self.assertLess(body.index('> **Fact**:'), body.index('Continuation paragraph.'))
        self.assertLess(body.index(data['cta_md']), body.index('## Frequently asked questions'))

    def test_duplicate_registered_domain_and_invalid_lengths_rejected(self):
        data = valid_article()
        data['sections'][2]['evidence']['source_url'] = 'https://different.ox.ac.uk/another'
        data['faqs'][0]['answer'] = 'Too short.'
        data['meta_title'] = 'x' * 66
        data['intro_md'] += '\u2014'
        errors = validation_errors(data, assemble_body(data))
        for fragment in ['registered domains', 'FAQ 1', '65 characters', 'em/en dashes']:
            self.assertTrue(any(fragment in e for e in errors), errors)

    @patch('pipeline.article.ping_indexnow', return_value=None)
    @patch('pipeline.article.CostGuard')
    @patch('pipeline.article.OUT_DIR')
    def test_retry_then_persist_only_valid_result(self, out_dir, guard, ping):
        out_dir.__truediv__.return_value.__truediv__.return_value.read_text.return_value = '{}'
        guard.return_value.check.return_value = True
        db = Mock()
        db.one.side_effect = lambda table, match: {'id': 'fixture', 'kind': 'long', 'channel': 'tradewinds'} if table == 'content' else None
        db.select.return_value = []
        db.upsert.side_effect = lambda table, row, on: row
        claude = Mock(channel=Channel('tradewinds'))
        good = valid_article()
        bad = copy.deepcopy(good)
        bad['faqs'] = []
        claude.run.side_effect = [(bad, 0), (good, 0)]
        result = write_article(db, 'fixture', claude=claude, script_data={'title': 'A Focused Explainer'})
        self.assertEqual(claude.run.call_count, 2)
        for call in claude.run.call_args_list:
            self.assertIn('Evidence labels must be exactly one of: "Fact", "Important", "Do You Know", "Stat", "Pro Tip".', call.args[1])
        # 95% of banked explainer bundles lost their article to repeated-domain evidence (2026-12-01);
        # both prompts must demand distinct domains per box and the exact CTA URL.
        first = claude.run.call_args_list[0].args[1]
        self.assertIn('DIFFERENT source organization', first)
        self.assertIn('never the same domain or organization twice', first)
        self.assertIn('The CTA must contain the exact channel URL', first)
        # The repair prompt carries the evidence rule only when evidence/CTA fields are being repaired.
        repair = claude.run.call_args_list[1].args[1]
        self.assertNotIn('Evidence boxes must each cite', repair)  # this failure was faqs-only
        self.assertEqual(guard.return_value.check.call_count, 2)
        self.assertIn('Use exactly 5 FAQs', claude.run.call_args.args[1])
        self.assertTrue(claude.run.call_args.kwargs['web_search'])
        self.assertEqual(claude.run.call_args.kwargs['max_searches'], 4)
        self.assertEqual(len(result['faqs']), 5)
        db.upsert.assert_called_once()

    @patch('pipeline.article.ping_indexnow', return_value=None)
    @patch('pipeline.article.CostGuard')
    @patch('pipeline.article.OUT_DIR')
    def test_evidence_failure_repair_prompt_demands_distinct_domains(self, out_dir, guard, ping):
        """The repeated-domain evidence failure that killed 95% of banked articles must
        reach the repair prompt with the distinct-domain rule spelled out."""
        out_dir.__truediv__.return_value.__truediv__.return_value.read_text.return_value = '{}'
        guard.return_value.check.return_value = True
        db = Mock()
        db.one.side_effect = lambda table, match: {'id': 'fixture', 'kind': 'long', 'channel': 'tradewinds'} if table == 'content' else None
        db.select.return_value = []
        claude = Mock(channel=Channel('tradewinds'))
        good = valid_article()
        bad = copy.deepcopy(good)
        bad['sections'][0]['evidence']['source_url'] = 'https://www.oecd.org/twice'  # duplicate domain
        claude.run.side_effect = [(bad, 0), (good, 0)]
        write_article(db, 'fixture', claude=claude, script_data={'title': 'A Focused Explainer'})
        repair = claude.run.call_args_list[1].args[1]
        self.assertIn('Evidence boxes must each cite a DIFFERENT source organization', repair)
        self.assertIn('never repeat a domain or organization across boxes', repair)
        self.assertIn('Keep exactly 3-4 boxes', repair)

    def test_required_boundaries_reject_bad_output(self):
        mutations = [
            (lambda d: d.update(sections=d['sections'][:3]), '4-6 sections'),
            (lambda d: d.update(meta_description='x' * 166), '165 characters'),
            (lambda d: d.update(intro_md='Short intro.'), '90-110 words'),
            (lambda d: d.update(quick_answer='Short answer.'), '30-40 words'),
            (lambda d: d.update(key_takeaways=['Only one']), '4-5 takeaways'),
            (lambda d: d.update(cta_md=d['primary_keyword']), 'exactly once'),
            (lambda d: d['sections'][0].update(heading=d['primary_keyword']), 'headings and intro'),
            (lambda d: d['sections'][0]['evidence'].update(source_url='javascript:alert(1)'), 'http(s)'),
        ]
        for mutate, expected in mutations:
            with self.subTest(expected=expected):
                data = valid_article()
                mutate(data)
                self.assertTrue(any(expected in e for e in validation_errors(data, assemble_body(data))))

    @patch('pipeline.article.ping_indexnow', return_value=None)
    @patch('pipeline.article.CostGuard')
    @patch('pipeline.article.OUT_DIR')
    def test_second_failure_never_saves(self, out_dir, guard, ping):
        out_dir.__truediv__.return_value.__truediv__.return_value.read_text.return_value = '{}'
        guard.return_value.check.return_value = True
        db = Mock()
        db.one.side_effect = lambda table, match: {'id': 'fixture', 'kind': 'long', 'channel': 'tradewinds'} if table == 'content' else None
        claude = Mock(channel=Channel('tradewinds'))
        bad = valid_article()
        bad['faqs'] = []
        claude.run.side_effect = [(copy.deepcopy(bad), 0), (copy.deepcopy(bad), 0)]
        with self.assertRaisesRegex(ValueError, 'Article validation failed'):
            write_article(db, 'fixture', claude=claude, script_data={'title': 'A Focused Explainer'})
        self.assertEqual(claude.run.call_count, 2)
        db.upsert.assert_not_called()

    def test_new_mechanical_boundaries(self):
        for field, value, fragment in [
            ('slug', 'Bad Slug', 'Slug'), ('entities', ['absent entity'], 'Entities'),
            ('self_qa', ['FAIL: topic'], 'Self QA'), ('cta_md', 'Only one paragraph', 'two paragraphs'),
        ]:
            data = valid_article()
            data[field] = value
            self.assertTrue(any(fragment in e for e in validation_errors(data, assemble_body(data))))
        data = valid_article()
        data['sections'][1]['body_md'] = data['primary_keyword'] + '\n\nContinuation.'
        self.assertTrue(any('450-600' in e for e in validation_errors(data, assemble_body(data))))

    def test_recover_persisted_article(self):
        from scripts.article_refresh import recover
        data = valid_article()
        row = {**data, 'body_md': assemble_body(data), 'takeaways': data['key_takeaways']}
        recovered = recover(row)
        self.assertEqual(len(recovered['sections']), 4)
        self.assertEqual(recovered['cta_md'], data['cta_md'])
        self.assertEqual(validation_errors(recovered, assemble_body(recovered)), [])

    def test_heading_evidence_table_and_entity_checks(self):
        mutations = [
            (lambda d: d['sections'][0].update(body_md='### One\n\n### Two\n\n### Three'), 'two H3s'),
            (lambda d: d['sections'][0].update(heading='lowercase heading'), 'Title Case'),
            (lambda d: d['sections'][0].update(body_md='No continuation.'), 'continuation'),
            (lambda d: d['sections'][1]['evidence'].update(source_name=d['sections'][0]['evidence']['source_name']), 'organizations'),
            (lambda d: d.update(meta_title=d['title'] + '!'), 'almost identical'),
        ]
        for mutate, fragment in mutations:
            data = valid_article()
            mutate(data)
            self.assertTrue(any(fragment in e for e in validation_errors(data, assemble_body(data))))

    def test_internal_links_rank_channel_then_overlap_and_exclude_self_drafts(self):
        current = {'id': 'self', 'channel': 'a', 'title': 'Orbital Science'}
        candidates = [dict(id=i, slug=i, channel=c, title=t, published_at=date)
                      for i, c, t, date in [('self', 'a', 'Orbital', 'now'),
                          ('draft', 'a', 'Orbital', None), ('other', 'b', 'Orbital Science', 'now'),
                          ('peer', 'a', 'Cooking', 'now'), ('match', 'a', 'Orbital Science', 'now')]]
        self.assertEqual([r['id'] for r in pick_internal_links(current, candidates)], ['match', 'peer', 'other'])

    def test_dash_cleanup_covers_nested_short_and_metadata(self):
        result = strip_script_dashes({'title': 'Title\u2014detail', 'description': 'Done. \u2014 Next.',
                                     'shorts': [{'script': 'Claim \u2013 caveat', 'hook_title': 'One\u2014two'}],
                                     'script': ['In 2020\u20132025, evidence changed.']})
        self.assertEqual(result['title'], 'Title, detail')
        self.assertEqual(result['description'], 'Done. Next.')
        self.assertEqual(result['shorts'][0]['script'], 'Claim, caveat')
        self.assertEqual(result['script'][0], 'In 2020\u20132025, evidence changed.')


if __name__ == '__main__':
    unittest.main()


class EvidenceLabelNormalization(unittest.TestCase):
    def test_aliases_are_canonical_in_validation_and_rendered_body(self):
        from pipeline.article import repair_article
        aliases = {
            'Did You Know': 'Do You Know', '  Did you know? ': 'Do You Know',
            'DYK': 'Do You Know', 'Statistic': 'Stat', 'Data': 'Stat',
            'Tip': 'Pro Tip', 'Key Fact': 'Fact', 'Fact Check': 'Fact',
            'Key Point': 'Important', 'Note': 'Important',
            '**fAcT:**': 'Fact', ' important! ': 'Important',
            'do you know?': 'Do You Know', 'STAT.': 'Stat', 'pro tip:': 'Pro Tip',
        }
        for alias, canonical in aliases.items():
            with self.subTest(alias=alias):
                data = valid_article()
                data['sections'][0]['evidence']['label'] = alias
                self.assertNotIn('Invalid evidence label', validation_errors(data, assemble_body(data)))
                self.assertEqual(data['sections'][0]['evidence']['label'], canonical)
                data['sections'][0]['evidence']['label'] = alias
                repaired = repair_article(data)
                self.assertEqual(repaired['sections'][0]['evidence']['label'], canonical)
                self.assertIn(f'> **{canonical}**:', assemble_body(repaired))

    def test_unknown_label_still_fails(self):
        from pipeline.article import repair_article
        data = valid_article()
        data['sections'][0]['evidence']['label'] = 'Unverified Rumor'
        data = repair_article(data)
        self.assertIn('Invalid evidence label', validation_errors(data, assemble_body(data)))
