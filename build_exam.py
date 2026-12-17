"""Build a local Inspera QTI 2.2 question set from a Markdown exam."""
import argparse
from decimal import InvalidOperation
import hashlib
from pathlib import Path
import re
import sys
import tempfile
from urllib.parse import urlsplit
import uuid
import xml.etree.ElementTree as ET
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

from exam_points import check_total, question_points
from markdown_exam import Prompt, QTI, q, read_exam
from qti_items import CHOICE_KINDS, build_item

CP = "http://www.imsglobal.org/xsd/imscp_v1p1"
LOM = "http://www.imsglobal.org/xsd/imsmd_v1p2"
QTI_METADATA = "http://www.imsglobal.org/xsd/imsqti_metadata_v2p2"
TEST_EXT = "http://ns.inspera.no"
ITEM_EXT = "http://www.inspera.no/qti"


def serialize(root, default_namespace):
    ET.register_namespace("", default_namespace)
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def add_resource_record(resources, id_, title, href, type_, object_type, lang):
    def cp(tag):
        return f"{{{CP}}}{tag}"

    def lom(parent, tag, text=None):
        child = ET.SubElement(parent, f"{{{LOM}}}{tag}")
        child.text = text
        return child

    res = ET.SubElement(resources, cp("resource"), identifier=id_, type=type_, href=href)
    meta = lom(ET.SubElement(res, cp("metadata")), "lom")
    name = lom(lom(lom(meta, "general"), "title"), "langstring", title)
    name.set("{http://www.w3.org/XML/1998/namespace}lang", lang)
    if object_type is not None:
        taxon = lom(lom(lom(meta, "classification"), "taxonpath"), "taxon")
        lom(taxon, "id", "objectType")
        lom(lom(taxon, "entry"), "langstring", object_type)
    ET.SubElement(res, cp("file"), href=href)
    return res


class Assets:
    def __init__(self, directory, members):
        self.directory = directory
        self.members = members

    def add(self, source):
        path = Path(source)
        if not source or path.is_absolute() or urlsplit(source).scheme:
            raise ValueError(f"Expected a relative asset path: {source}")
        data = (self.directory / path).read_bytes()
        suffix = path.suffix.lower()
        if not re.fullmatch(r"\.[a-z0-9]+", suffix):
            raise ValueError(f"Missing or invalid file extension: {source}")
        name = "resources/" + hashlib.sha256(data).hexdigest() + suffix
        self.members[name] = data
        return name, data


def exam_resources(test, records, assets, manifest_resource):
    if not isinstance(records, list):
        raise ValueError("resources must be a list")
    if not records:
        return
    parent = ET.SubElement(test, q("additionalResources"))
    for row in records:
        if not isinstance(row, dict) or not row.get("title") or ("file" in row) == ("url" in row):
            raise ValueError("Each resource needs a title and either a file or URL")
        is_file = "file" in row
        allowed = {"title", "file"} if is_file else {"title", "url", "match", "rootUrl"}
        if row.keys() - allowed:
            raise ValueError(f"Unknown resource setting in {row['title']}")
        res = ET.SubElement(parent, q("resource"), type="file" if is_file else "link")
        ET.SubElement(res, q("title")).text = row["title"]
        if is_file:
            target, _ = assets.add(row["file"])
            ET.SubElement(manifest_resource, f"{{{CP}}}file", href=target)
        else:
            target = row["url"]
            if urlsplit(target).scheme not in ("https", "http"):
                raise ValueError(f"Invalid resource URL: {target}")
        ET.SubElement(res, q("link")).text = target
        for key, name in (("match", "linkMatch"), ("rootUrl", "rootUrl")):
            if key in row:
                ET.SubElement(res, q(name)).text = row[key]


def build(source, output):
    if source.resolve() == output.resolve():
        raise ValueError("Use different paths for the Markdown and output ZIP")
    meta, sections = read_exam(source)
    point_check = check_total(question_points(sections), meta)
    total = point_check["computed_total"]
    if point_check["status"] == "mismatch":
        raise ValueError(f"Question maxima sum to {total}, expected {point_check['declared_total']}")
    title = meta["title"]
    lang = meta.get("lang", "en-US")
    package_id = uuid.uuid5(uuid.NAMESPACE_URL, "inspera-markdown:" + title).hex
    test_id = "exam_" + package_id
    members = {}
    assets = Assets(source.parent, members)
    test = ET.Element(q("assessmentTest"), identifier=test_id, title=title)
    test.set(f"{{{TEST_EXT}}}supportedLanguages", lang.lower().replace("-", "_"))

    manifest = ET.Element(f"{{{CP}}}manifest", identifier="manifest_" + package_id, version="1.1")
    ET.SubElement(manifest, f"{{{CP}}}organizations")
    resources = ET.SubElement(manifest, f"{{{CP}}}resources")
    assessment_file = "assessment.xml"
    test_res = add_resource_record(resources, test_id, title, assessment_file,
                                   "imsqti_test_xmlv2p2", "content_structure_assessment", lang)
    exam_resources(test, meta.get("resources", []), assets, test_res)
    part = ET.SubElement(test, q("testPart"), identifier="part_" + package_id,
                         navigationMode="nonlinear", submissionMode="simultaneous")
    for index, section in enumerate(sections, 1):
        sec = ET.SubElement(part, q("assessmentSection"), identifier=f"section_{index}",
                            title=section.title, visible="false")
        sec.set(f"{{{TEST_EXT}}}allowStimulusResizing", "true")
        sec.set(f"{{{TEST_EXT}}}stimulusSize", "50")
        for item in section.items:
            item_id = "item_" + uuid.uuid5(uuid.UUID(package_id), item.id).hex
            href = item_id + ".xml"
            prompt = Prompt(assets.add)
            try:
                prompt.blocks(prompt.body, item.blocks)
                xml = build_item(item_id, item.title, item.kind, item.attrs, prompt.body, lang)
            except (ValueError, InvalidOperation, OSError) as exc:
                raise ValueError(f"{item.id}: {exc}") from exc
            members[href] = xml
            ET.SubElement(sec, q("assessmentItemRef"), href=href, identifier=item_id)
            root = ET.fromstring(xml)
            resource = add_resource_record(resources, item_id, item.title, href, "imsqti_item_xmlv2p2",
                                           root.get(f"{{{ITEM_EXT}}}objectType"), lang)
            if item.kind in ("true-false", "text-entry", *CHOICE_KINDS):
                metadata = resource.find(f"{{{CP}}}metadata")
                qti_metadata = ET.SubElement(metadata, f"{{{QTI_METADATA}}}qtiMetadata")
                interaction = "textEntryInteraction" if item.kind == "text-entry" else "choiceInteraction"
                ET.SubElement(qti_metadata, f"{{{QTI_METADATA}}}interactionType").text = interaction
            for asset in sorted({img.attrib["src"] for img in root.iter(q("img"))}):
                ET.SubElement(resource, f"{{{CP}}}file", href=asset)
            ET.SubElement(test_res, f"{{{CP}}}dependency", identifierref=item_id)
    ET.register_namespace("inspera", TEST_EXT)
    members[assessment_file] = serialize(test, QTI)
    ET.register_namespace("imsmd", LOM)
    ET.register_namespace("imsqti", QTI_METADATA)
    members["imsmanifest.xml"] = serialize(manifest, CP)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=output.parent, suffix=".tmp", delete=False) as tmp:
        tmp_path = Path(tmp.name)
    try:
        with ZipFile(tmp_path, "w") as archive:
            for name in ["imsmanifest.xml", *sorted(members.keys() - {"imsmanifest.xml"})]:
                entry = ZipInfo(name)
                entry.external_attr = 0o100644 << 16
                archive.writestr(entry, members[name], compress_type=ZIP_DEFLATED)
        tmp_path.replace(output)
    finally:
        tmp_path.unlink(missing_ok=True)
    print(f"{output} — {len(sections)} sections, {sum(len(s.items) for s in sections)} items, {total} marks")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("markdown", type=Path)
    parser.add_argument("-o", "--output", type=Path)
    args = parser.parse_args()
    try:
        build(args.markdown, args.output or args.markdown.with_suffix(".qti.zip"))
    except (ValueError, InvalidOperation, OSError) as exc:
        sys.exit(str(exc))


if __name__ == "__main__":
    main()
