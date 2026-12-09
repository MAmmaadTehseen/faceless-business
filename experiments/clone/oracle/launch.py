"""Retry-launch the Always Free ARM worker on OCI until capacity appears.

Creates (once) a VCN + internet gateway + public subnet in the root compartment, finds the newest
Canonical Ubuntu 24.04 aarch64 image, then calls LaunchInstance every --interval seconds until it
stops failing with "Out of capacity". Writes oracle/instance.json on success. Never upgrades the
account; the shape/size are inside the Always Free limits of this tenancy (2 OCPU / 12 GB).
"""
import json, time, sys, argparse, pathlib, subprocess
import oci

HERE = pathlib.Path(__file__).resolve().parent
SSH_PUB = pathlib.Path.home() / ".ssh/oracle_clone.pub"
NAME, OCPUS, MEM_GB, BOOT_GB = "clone-worker", 2, 12, 120

def log(*a): print(time.strftime("%Y-%m-%d %H:%M:%S"), *a, flush=True)

def ensure_network(vcn_client, comp):
    vcns = [v for v in vcn_client.list_vcns(comp).data if v.lifecycle_state == "AVAILABLE"]   # reuse any root VCN (free tier allows 2 total)
    if vcns:
        vcn = vcns[0]
    else:
        log("creating VCN")
        vcn = vcn_client.create_vcn(oci.core.models.CreateVcnDetails(cidr_block="10.0.0.0/16", display_name="clone-vcn", compartment_id=comp, dns_label="clonevcn")).data
        oci.wait_until(vcn_client, vcn_client.get_vcn(vcn.id), "lifecycle_state", "AVAILABLE")
    igws = [g for g in vcn_client.list_internet_gateways(comp, vcn_id=vcn.id).data if g.lifecycle_state == "AVAILABLE"]
    igw = igws[0] if igws else vcn_client.create_internet_gateway(oci.core.models.CreateInternetGatewayDetails(compartment_id=comp, vcn_id=vcn.id, is_enabled=True, display_name="clone-igw")).data
    rt = vcn_client.get_route_table(vcn.default_route_table_id).data
    if not any(r.network_entity_id == igw.id for r in rt.route_rules):
        vcn_client.update_route_table(rt.id, oci.core.models.UpdateRouteTableDetails(route_rules=[oci.core.models.RouteRule(destination="0.0.0.0/0", destination_type="CIDR_BLOCK", network_entity_id=igw.id)]))
    subs = [s for s in vcn_client.list_subnets(comp, vcn_id=vcn.id).data if s.lifecycle_state == "AVAILABLE"]
    if subs:
        return subs[0]
    log("creating public subnet")
    sub = vcn_client.create_subnet(oci.core.models.CreateSubnetDetails(compartment_id=comp, vcn_id=vcn.id, cidr_block="10.0.0.0/24", display_name="clone-public", dns_label="pub", prohibit_public_ip_on_vnic=False)).data
    oci.wait_until(vcn_client, vcn_client.get_subnet(sub.id), "lifecycle_state", "AVAILABLE")
    return sub

def ubuntu_image(compute, comp):
    imgs = compute.list_images(comp, operating_system="Canonical Ubuntu", operating_system_version="24.04", shape="VM.Standard.A1.Flex", sort_by="TIMECREATED", sort_order="DESC").data
    imgs = [i for i in imgs if "aarch64" in i.display_name and "Minimal" not in i.display_name]
    return imgs[0]

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--interval", type=int, default=300); ap.add_argument("--once", action="store_true"); a = ap.parse_args()
    cfg = oci.config.from_file(); comp = cfg["tenancy"]
    identity = oci.identity.IdentityClient(cfg); compute = oci.core.ComputeClient(cfg); vcn_client = oci.core.VirtualNetworkClient(cfg)
    ad = identity.list_availability_domains(comp).data[0].name
    existing = [i for i in compute.list_instances(comp).data if i.display_name == NAME and i.lifecycle_state not in ("TERMINATED", "TERMINATING")]
    if existing:
        log("instance already exists:", existing[0].id, existing[0].lifecycle_state); inst = existing[0]
    else:
        subnet = ensure_network(vcn_client, comp); image = ubuntu_image(compute, comp); log("image", image.display_name)
        details = oci.core.models.LaunchInstanceDetails(
            availability_domain=ad, compartment_id=comp, display_name=NAME, shape="VM.Standard.A1.Flex",
            shape_config=oci.core.models.LaunchInstanceShapeConfigDetails(ocpus=OCPUS, memory_in_gbs=MEM_GB),
            source_details=oci.core.models.InstanceSourceViaImageDetails(image_id=image.id, boot_volume_size_in_gbs=BOOT_GB),
            create_vnic_details=oci.core.models.CreateVnicDetails(subnet_id=subnet.id, assign_public_ip=True, display_name=NAME),
            metadata={"ssh_authorized_keys": SSH_PUB.read_text().strip()})
        attempt = 0
        while True:
            attempt += 1
            # Alternate full size with a small 1 OCPU / 6 GB request: smaller asks clear capacity more often
            # and a running instance can be resized up later.
            small = attempt % 2 == 0
            details.shape_config = oci.core.models.LaunchInstanceShapeConfigDetails(ocpus=1 if small else OCPUS, memory_in_gbs=6 if small else MEM_GB)
            try:
                inst = compute.launch_instance(details).data; log("LAUNCHED", inst.id, "small" if small else "full"); break
            except oci.exceptions.ServiceError as e:
                if e.status == 500 and "capacity" in (e.message or "").lower():
                    log(f"attempt {attempt} ({'1/6' if small else '2/12'}): out of capacity")
                elif e.status == 429:
                    log(f"attempt {attempt}: rate limited")
                else:
                    log("ERROR", e.status, e.code, e.message); raise
            if a.once: sys.exit(1)
            time.sleep(a.interval)
    inst = oci.wait_until(compute, compute.get_instance(inst.id), "lifecycle_state", "RUNNING", max_wait_seconds=900).data
    vnic_id = compute.list_vnic_attachments(comp, instance_id=inst.id).data[0].vnic_id
    vnic = vcn_client.get_vnic(vnic_id).data
    info = dict(id=inst.id, name=NAME, public_ip=vnic.public_ip, private_ip=vnic.private_ip, shape=inst.shape, ocpus=OCPUS, memory_gb=MEM_GB, region=cfg["region"], created=inst.time_created.isoformat())
    (HERE / "instance.json").write_text(json.dumps(info, indent=2)); log("RUNNING", json.dumps(info))
    subprocess.run(["notify-send", "Oracle clone-worker is up", f"ssh -i ~/.ssh/oracle_clone ubuntu@{vnic.public_ip}"], check=False)

if __name__ == "__main__": main()
