import os
import sys
import subprocess
import re
import csv
import json
import threading
import pandas as pd
from flask import Flask, render_template, request, jsonify

app = Flask(__name__)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
TAG_EXTRACTOR_DIR = os.path.abspath(os.path.join(BASE_DIR, "..", "tag_extractor"))

# Support containerized / standalone data folder
if os.path.exists(os.path.join(DATA_DIR, "equipment_list.csv")):
    EQUIPMENT_LIST_PATH = os.path.join(DATA_DIR, "equipment_list.csv")
else:
    EQUIPMENT_LIST_PATH = os.path.join(TAG_EXTRACTOR_DIR, "equipment_list.csv")

if os.path.exists(os.path.join(DATA_DIR, "extracted_tags.csv")):
    EXTRACTED_TAGS_PATH = os.path.join(DATA_DIR, "extracted_tags.csv")
else:
    EXTRACTED_TAGS_PATH = os.path.join(TAG_EXTRACTOR_DIR, "extracted_tags.csv")

if os.path.exists(os.path.join(DATA_DIR, "assai_docs_index.csv")):
    ASSAI_DOCS_INDEX_PATH = os.path.join(DATA_DIR, "assai_docs_index.csv")
else:
    ASSAI_DOCS_INDEX_PATH = os.path.join(BASE_DIR, "assai_docs_index.csv")

# Global data indexes
TAG_INDEX = {}  # tag_num_upper -> info dict
MR_INDEX = {}   # mr_num_upper -> list of tag info dicts
UNMATCHED_TAGS = []
ASSAI_DOCS = {}  # mr_num_upper -> list of {doc_code, doc_title, pk_seq_nr}

def clean_str(val):
    if pd.isna(val) or val is None:
        return ""
    s = str(val).strip()
    return "" if s.lower() == "nan" else s

def load_assai_docs_index():
    """Load pre-indexed Assai document records from CSV."""
    global ASSAI_DOCS
    ASSAI_DOCS.clear()

    if not os.path.exists(ASSAI_DOCS_INDEX_PATH):
        print(f"[INFO] No assai_docs_index.csv found. Documents will not be shown.", flush=True)
        return

    try:
        with open(ASSAI_DOCS_INDEX_PATH, 'r', encoding='utf-8-sig') as f:
            reader = csv.DictReader(f, delimiter=';')
            count = 0
            for row in reader:
                mr = row.get("MR Number", "").strip()
                if not mr:
                    continue
                mr_key = mr.upper()
                if mr_key not in ASSAI_DOCS:
                    ASSAI_DOCS[mr_key] = []
                pk = row.get("pk_seq_nr", "").strip()
                if not pk:
                    continue  # Skip entries without pk_seq_nr
                ASSAI_DOCS[mr_key].append({
                    "doc_code": row.get("Document Code", "").strip(),
                    "doc_title": row.get("Document Title", "").strip(),
                    "pk_seq_nr": pk,
                    "row_index": row.get("Row Index", "").strip(),
                })
                count += 1
        print(f"Loaded assai_docs_index.csv: {count} document records across {len(ASSAI_DOCS)} MRs.", flush=True)
    except Exception as e:
        print(f"[ERROR] Failed to load assai_docs_index.csv: {e}", flush=True)

def load_and_index_data():
    global TAG_INDEX, MR_INDEX, UNMATCHED_TAGS
    TAG_INDEX.clear()
    MR_INDEX.clear()

    print("\n========================================================", flush=True)
    print("EQUIPMENT LOOKUP APP INITIALIZATION", flush=True)
    print("========================================================", flush=True)

    # 1. Read equipment_list.csv
    df_eq = None
    if os.path.exists(EQUIPMENT_LIST_PATH):
        try:
            df_eq = pd.read_csv(EQUIPMENT_LIST_PATH, sep=';', encoding='cp1251')
            print(f"Loaded equipment_list.csv: {len(df_eq)} rows.", flush=True)
        except Exception as e:
            print(f"[ERROR] Failed to load equipment_list.csv: {e}", flush=True)
    else:
        print(f"[WARNING] File not found: {EQUIPMENT_LIST_PATH}", flush=True)

    # 2. Read extracted_tags.csv
    extracted_map = {} # tag_num -> {mr, title, source_file}
    if os.path.exists(EXTRACTED_TAGS_PATH):
        try:
            df_ext = pd.read_csv(EXTRACTED_TAGS_PATH, sep=';', encoding='utf-8-sig')
            for _, row in df_ext.iterrows():
                tag = clean_str(row.get("Tag Number"))
                if tag:
                    extracted_map[tag.upper()] = {
                        "tag": tag,
                        "title": clean_str(row.get("Equipment Title")),
                        "mr": clean_str(row.get("Material Requisition Number")),
                        "source_file": clean_str(row.get("Source File"))
                    }
            print(f"Loaded extracted_tags.csv: {len(extracted_map)} tags.", flush=True)
        except Exception as e:
            print(f"[ERROR] Failed to load extracted_tags.csv: {e}", flush=True)

    # Index equipment_list.csv rows
    eq_tags = set()
    if df_eq is not None:
        for _, row in df_eq.iterrows():
            tag = clean_str(row.get("TAG NUMBER"))
            mr = clean_str(row.get("Material Requisition Number"))
            if not tag:
                continue

            tag_key = tag.upper()
            eq_tags.add(tag_key)

            # Get dimensions & weights
            dim_len = clean_str(row.get("EQUIPMENT DIMENSIONS: Length"))
            dim_wid = clean_str(row.get("EQUIPMENT DIMENSIONS: Width "))
            if not dim_wid:
                dim_wid = clean_str(row.get("EQUIPMENT DIMENSIONS: Width"))
            dim_hei = clean_str(row.get("EQUIPMENT DIMENSIONS: Height"))
            dim_dia = clean_str(row.get("EQUIPMENT DIMENSIONS: Diameter"))

            unit_w = clean_str(row.get("UNIT INSTALLATION WEIGHT (item weight without internals and aux structures)"))
            tot_w = clean_str(row.get("TOTAL INSTALLATION WEIGHT (sum of each item weight, and for packages only, also sum of  internals, bulk material and auxiliary structure weight)"))
            if not tot_w:
                tot_w = clean_str(row.get("TOTAL INSTALLATION WEIGHT"))

            ext_info = extracted_map.get(tag_key, {})

            info = {
                "tag": tag,
                "mr": mr if mr else ext_info.get("mr", ""),
                "name": clean_str(row.get("DESCRIPTION")) or ext_info.get("title", ""),
                "unit": clean_str(row.get("UNIT")),
                "ca": clean_str(row.get("CA")),
                "parent_tag": clean_str(row.get("PARENT TAG NUMBER")),
                "quantity": clean_str(row.get("QUANTITY")),
                "type_of_equipment": clean_str(row.get("TYPE OF EQUIPMENT")),
                "dimensions": {
                    "length": dim_len or "N/A",
                    "width": dim_wid or "N/A",
                    "height": dim_hei or "N/A",
                    "diameter": dim_dia or "N/A"
                },
                "weights": {
                    "unit_weight": unit_w or "N/A",
                    "total_weight": tot_w or "N/A"
                },
                "source_file": ext_info.get("source_file", ""),
                "in_equipment_list": True
            }

            TAG_INDEX[tag_key] = info

            # Add to MR index
            if mr:
                mr_key = mr.upper()
                if mr_key not in MR_INDEX:
                    MR_INDEX[mr_key] = []
                MR_INDEX[mr_key].append(info)

    # Check unmatched extracted tags
    extracted_keys = set(extracted_map.keys())
    unmatched_keys = extracted_keys - eq_tags
    UNMATCHED_TAGS = sorted(list(unmatched_keys))

    # Add unmatched extracted tags into TAG_INDEX as well so they are searchable
    for u_key in UNMATCHED_TAGS:
        ext = extracted_map[u_key]
        info = {
            "tag": ext["tag"],
            "mr": ext["mr"],
            "name": ext["title"] or "N/A",
            "unit": "N/A",
            "ca": "N/A",
            "parent_tag": "N/A",
            "quantity": "N/A",
            "type_of_equipment": "N/A",
            "dimensions": {"length": "N/A", "width": "N/A", "height": "N/A", "diameter": "N/A"},
            "weights": {"unit_weight": "N/A", "total_weight": "N/A"},
            "source_file": ext.get("source_file", ""),
            "in_equipment_list": False
        }
        TAG_INDEX[u_key] = info
        if ext["mr"]:
            mr_key = ext["mr"].upper()
            if mr_key not in MR_INDEX:
                MR_INDEX[mr_key] = []
            # Append if not already in MR list
            if not any(item["tag"].upper() == u_key for item in MR_INDEX[mr_key]):
                MR_INDEX[mr_key].append(info)

    matched_count = len(extracted_keys.intersection(eq_tags))
    print(f"Extracted Tags Matched in equipment_list.csv: {matched_count}", flush=True)
    print(f"Extracted Tags NOT Found in equipment_list.csv ({len(UNMATCHED_TAGS)}):", flush=True)
    for u in UNMATCHED_TAGS:
        print(f"  - {u} (MR: {extracted_map[u]['mr']})", flush=True)
    print("========================================================\n", flush=True)

# Initialize data indexes
load_and_index_data()
load_assai_docs_index()

@app.route("/api/reload-docs-index")
def api_reload_docs_index():
    load_assai_docs_index()
    return jsonify({
        "status": "success",
        "indexed_mrs": len(ASSAI_DOCS),
        "total_docs": sum(len(v) for v in ASSAI_DOCS.values()),
        "message": "Assai documents index reloaded successfully."
    })

@app.route("/api/all-mrs")
def api_all_mrs():
    mrs_list = []
    for mr_key in sorted(MR_INDEX.keys()):
        tags = MR_INDEX[mr_key]
        mr_real_num = tags[0]["mr"] if tags and tags[0].get("mr") else mr_key
        sample_name = tags[0]["name"] if tags and tags[0].get("name") else ""
        mrs_list.append({
            "mr_number": mr_real_num,
            "tag_count": len(tags),
            "sample_equipment": sample_name,
            "unit": tags[0].get("unit", "") if tags else "",
            "ca": tags[0].get("ca", "") if tags else ""
        })
    return jsonify({
        "status": "success",
        "count": len(mrs_list),
        "mrs": mrs_list
    })

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/api/search")
def api_search():
    query = request.args.get("q", "").strip()
    if not query:
        return jsonify({"type": "empty", "results": []})

    q_upper = query.upper()
    
    # 1. Exact or partial Tag Match
    if q_upper in TAG_INDEX:
        return jsonify({
            "type": "tag",
            "query": query,
            "data": TAG_INDEX[q_upper]
        })
        
    # 2. Exact or partial MR Match
    if q_upper in MR_INDEX:
        return jsonify({
            "type": "mr",
            "query": query,
            "mr_number": query,
            "tags": MR_INDEX[q_upper]
        })

    # Partial search matching
    matched_tags = []
    for t_key, info in TAG_INDEX.items():
        if q_upper in t_key or q_upper in info["tag"].upper():
            matched_tags.append(info)
            if len(matched_tags) >= 20:
                break
                
    if matched_tags:
        if len(matched_tags) == 1:
            return jsonify({
                "type": "tag",
                "query": query,
                "data": matched_tags[0]
            })
        return jsonify({
            "type": "tag_list",
            "query": query,
            "tags": matched_tags
        })

    matched_mrs = []
    for mr_key in MR_INDEX:
        if q_upper in mr_key:
            matched_mrs.append(mr_key)
            if len(matched_mrs) >= 10:
                break

    if matched_mrs:
        all_mr_tags = []
        for mk in matched_mrs:
            all_mr_tags.extend(MR_INDEX[mk])
        return jsonify({
            "type": "mr",
            "query": query,
            "mr_number": matched_mrs[0],
            "tags": all_mr_tags
        })

    return jsonify({
        "type": "not_found",
        "query": query,
        "message": f"No Equipment Tag or Material Requisition found matching '{query}'"
    })

@app.route("/api/tag/<tag_id>")
def api_get_tag(tag_id):
    t_key = tag_id.strip().upper()
    if t_key in TAG_INDEX:
        info = TAG_INDEX[t_key]
        
        # Build Assai document links & Project Portal links
        mr = info.get("mr", "")
        mr = info.get("mr", "")
        tag = info.get("tag", "")
        
        assai_mr_url = f"https://assai.silleno.kz/AWSilleno/forward.aweb?page=root/body&subclass_type=DES_DOC&qsEntity=DOCS&qsStr={mr}" if mr else ""
        assai_tag_url = f"https://assai.silleno.kz/AWSilleno/forward.aweb?page=root/body&subclass_type=DES_DOC&qsEntity=DOCS&qsStr={tag}" if tag else ""
        assai_search_url = assai_tag_url or assai_mr_url

        return jsonify({
            "status": "success",
            "data": info,
            "assai_mr_url": assai_mr_url,
            "assai_tag_url": assai_tag_url,
            "assai_search_url": assai_search_url,
            "project_portal": {
                "mr": mr,
                "label": "Open in Project Portal"
            }
        })
    else:
        return jsonify({"status": "error", "message": f"Tag '{tag_id}' not found"}), 404

@app.route("/api/mr/<mr_id>")
def api_get_mr(mr_id):
    mr_key = mr_id.strip().upper()
    if mr_key in MR_INDEX:
        tags = MR_INDEX[mr_key]
        return jsonify({
            "status": "success",
            "mr_number": mr_id,
            "count": len(tags),
            "tags": tags,
        })
    else:
        return jsonify({"status": "error", "message": f"Material Requisition '{mr_id}' not found"}), 404

@app.route("/api/open-portal/<mr_id>")
def api_open_portal(mr_id):
    """Launch detached desktop process to automate Project Portal MR search."""
    try:
        mr_num = mr_id.strip()
        portal_search_term = mr_num
        if portal_search_term.upper().startswith("4503-"):
            portal_search_term = portal_search_term[5:]

        script_path = os.path.join(BASE_DIR, "run_portal.py")
        cmd = [sys.executable, script_path, mr_num]
        print(f"[Flask] Launching portal subprocess: {cmd}", flush=True)

        proc = subprocess.Popen(cmd, cwd=BASE_DIR)
        pid = proc.pid
        print(f"[Flask] Portal subprocess PID {pid} started successfully.", flush=True)

        return jsonify({
            "status": "success",
            "message": f"Opening Project Portal and searching for '{portal_search_term}'...",
            "mr_number": mr_num,
            "search_term": portal_search_term,
            "pid": pid
        })
    except Exception as e:
        import traceback
        err_msg = f"{e}\n{traceback.format_exc()}"
        print(f"[Flask] api_open_portal error: {err_msg}", flush=True)
        return jsonify({
            "status": "error",
            "message": f"Failed to launch portal: {str(e)}"
        }), 500

@app.route("/api/unmatched-tags")
def api_unmatched_tags():
    return jsonify({
        "count": len(UNMATCHED_TAGS),
        "unmatched_tags": UNMATCHED_TAGS
    })

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
