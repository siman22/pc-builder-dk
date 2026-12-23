"""Trim a BuildCores OpenDB zip to the PC part fields the app needs.

Usage: python tools/build_specs.py path/to/opendb.zip
"""
import gzip
import json
import pathlib
import sys
import zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
FIELDS = {
    "CPU": ["socket", "cores", "cache", "specifications"],
    "GPU": ["chipset", "memory", "tdp", "length", "total_slot_width", "power_connectors"],
    "Motherboard": ["socket", "form_factor", "chipset", "memory", "m2_slots", "storage_devices"],
    "RAM": ["speed", "ram_type", "form_factor", "modules", "cas_latency", "height"],
    "PCCase": ["form_factor", "supported_motherboard_form_factors", "max_video_card_length",
               "max_cpu_cooler_height"],
    "PSU": ["wattage", "form_factor", "efficiency_rating", "modular", "length", "connectors"],
    "CPUCooler": ["height", "cpu_sockets", "water_cooled", "radiator_size"],
    "Storage": ["capacity", "storage_type", "form_factor", "interface", "nvme"],
}
# In these fields a zero means "nobody filled this in", not a real measurement.
ZERO_IS_UNKNOWN = {"height", "length", "tdp", "max_video_card_length", "max_cpu_cooler_height"}


def trim(category, raw):
    part = {"id": raw["opendb_id"], "category": category, "name": raw["metadata"]["name"]}
    for field in FIELDS[category]:
        value = raw.get(field)
        if field in ZERO_IS_UNKNOWN and value == 0:
            value = None
        part[field] = value
    if category == "PSU":
        # Every modern ATX unit powers a CPU, and any real 450 W+ unit powers a GPU.
        plugs = part["connectors"] = dict(part["connectors"] or {})
        if not plugs.get("eps_8_pin"):
            plugs["eps_8_pin"] = None
        if (part["wattage"] or 0) >= 450 and not plugs.get("pcie_6_plus_2_pin") \
                and not plugs.get("pcie_12vhpwr"):
            plugs["pcie_6_plus_2_pin"] = None
    return part


def main(zip_path):
    archive = zipfile.ZipFile(zip_path)
    parts = []
    for name in archive.namelist():
        bits = name.split("/")
        if len(bits) == 4 and bits[1] == "open-db" and bits[2] in FIELDS and name.endswith(".json"):
            parts.append(trim(bits[2], json.loads(archive.read(name))))
    parts.sort(key=lambda p: (p["category"], p["id"]))
    out = {"source": "https://github.com/buildcores/buildcores-open-db",
           "commit": archive.comment.decode(), "licence": "CC BY-NC-SA 4.0", "parts": parts}
    target = ROOT / "data" / "specs.json.gz"
    with gzip.open(target, "wt", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, separators=(",", ":"))
    print(f"{len(parts)} parts, {target.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main(sys.argv[1])
