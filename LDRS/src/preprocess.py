import os
import re
from pathlib import Path

FIELD_ORDER = [
    "Section:",
    "Domain:",
    "Title:",
    "Legal Provision:",
    "Applicable Scenarios:",
    "Landmark Case Law:",
    "Charges/Action:",
]

SECTION_BLOCK_PATTERN = re.compile(r"^Section:\s*.*?(?=^Section:\s*|\Z)", re.MULTILINE | re.DOTALL)
DEFAULT_DATA_DIR = Path(__file__).resolve().parent.parent / "data" / "raw_documents"

def clean_text(text):
    text = re.sub(r'\s+', ' ', text)
    return text.strip()


def _extract_field(text, label, next_labels):
    labels_pattern = "|".join(re.escape(item) for item in next_labels)
    pattern = rf"{re.escape(label)}\s*(.*?)(?=(?:\s*(?:{labels_pattern})\s*)|$)"
    match = re.search(pattern, text, flags=re.IGNORECASE)
    return clean_text(match.group(1)) if match else ""


def parse_section_block(section_text):
    section_header = _extract_field(section_text, "Section:", FIELD_ORDER[1:])
    domain = _extract_field(section_text, "Domain:", FIELD_ORDER[2:])
    title = _extract_field(section_text, "Title:", FIELD_ORDER[3:])
    legal_provision = _extract_field(section_text, "Legal Provision:", FIELD_ORDER[4:])
    applicable_scenarios = _extract_field(section_text, "Applicable Scenarios:", FIELD_ORDER[5:])
    landmark_case_law = _extract_field(section_text, "Landmark Case Law:", FIELD_ORDER[6:])
    charges_action = _extract_field(section_text, "Charges/Action:", [])

    act_name = section_header.split(" - ", 1)[0].strip() if section_header else ""
    if not act_name and title:
        act_name = title

    searchable_text = clean_text(" ".join([
        section_header,
        domain,
        title,
        legal_provision,
        applicable_scenarios,
        landmark_case_law,
        charges_action,
    ]))

    return {
        "section": section_header,
        "domain": domain,
        "title": title,
        "legal_provision": legal_provision,
        "applicable_scenarios": applicable_scenarios,
        "landmark_case_law": landmark_case_law,
        "charges_action": charges_action,
        "act_name": act_name,
        "searchable_text": searchable_text,
    }


def build_search_text(parsed):
    parts = [
        f"Section: {parsed.get('section') or ''}",
        f"Domain: {parsed.get('domain') or ''}",
        f"Title: {parsed.get('title') or ''}",
        f"Legal Provision: {parsed.get('legal_provision') or ''}",
        f"Applicable Scenarios: {parsed.get('applicable_scenarios') or ''}",
        f"Landmark Case Law: {parsed.get('landmark_case_law') or ''}",
        f"Charges/Action: {parsed.get('charges_action') or ''}",
        f"Act: {parsed.get('act_name') or ''}",
    ]
    return clean_text(" ".join(parts))


def _iter_section_blocks(content):
    blocks = [match.group(0) for match in SECTION_BLOCK_PATTERN.finditer(content)]
    if blocks:
        return blocks

    raw_sections = content.split("Section:")
    return ["Section:" + section for section in raw_sections if section.strip()]

def load_and_chunk_documents(data_dir=DEFAULT_DATA_DIR, chunk_size=200):
    documents = []
    
    if not os.path.exists(data_dir):
        print(f"Directory {data_dir} does not exist.")
        return documents

    for filename in os.listdir(data_dir):
        if filename.endswith(".txt"):
            path = os.path.join(data_dir, filename)
            with open(path, "r", encoding="utf-8") as f:
                content = f.read()

                for idx, section in enumerate(_iter_section_blocks(content)):
                    chunk = clean_text(section)
                    if not chunk:
                        continue

                    parsed = parse_section_block(chunk)
                    parsed["search_text"] = build_search_text(parsed)
                    documents.append({
                        "id": f"{filename}_section_{idx}",
                        "source": filename,
                        "text": chunk,
                        **parsed,
                    })
    return documents

if __name__ == "__main__":
    docs = load_and_chunk_documents()
    print(f"Loaded and chunked {len(docs)} individual statute section(s).")