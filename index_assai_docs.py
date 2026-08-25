"""
Assai Document Index Builder

Scrapes pk_seq_nr values and document metadata from Assai Web for each MR.
Does NOT download any files — just collects the data needed to construct
direct download links (POST to download.aweb).

Uses Playwright with persistent Chrome profile (same as tag_extractor).

Usage:
    python index_assai_docs.py
"""

import os
import csv
import time
import json
import pandas as pd
from urllib.parse import parse_qs
from playwright.sync_api import sync_playwright

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
TAG_EXTRACTOR_DIR = os.path.abspath(os.path.join(BASE_DIR, "..", "tag_extractor"))
EQUIPMENT_LIST_PATH = os.path.join(TAG_EXTRACTOR_DIR, "equipment_list.csv")
EXTRACTED_TAGS_PATH = os.path.join(TAG_EXTRACTOR_DIR, "extracted_tags.csv")
OUTPUT_CSV_PATH = os.path.join(BASE_DIR, "assai_docs_index.csv")


def get_unique_requisitions():
    """Collect unique MR numbers from both equipment_list.csv and extracted_tags.csv."""
    mr_set = set()

    if os.path.exists(EQUIPMENT_LIST_PATH):
        try:
            df = pd.read_csv(EQUIPMENT_LIST_PATH, sep=';', encoding='cp1251')
            for col in df.columns:
                if 'Material Requisition' in col:
                    vals = df[col].dropna().astype(str).str.strip().unique()
                    for v in vals:
                        if v and v.upper() != 'HOLD' and len(v) > 3:
                            mr_set.add(v)
                    break
        except Exception as e:
            print(f"[ERROR] Reading equipment_list.csv: {e}", flush=True)

    if os.path.exists(EXTRACTED_TAGS_PATH):
        try:
            df = pd.read_csv(EXTRACTED_TAGS_PATH, sep=';', encoding='utf-8-sig')
            if 'Material Requisition Number' in df.columns:
                vals = df['Material Requisition Number'].dropna().astype(str).str.strip().unique()
                for v in vals:
                    if v and len(v) > 3:
                        mr_set.add(v)
        except Exception as e:
            print(f"[ERROR] Reading extracted_tags.csv: {e}", flush=True)

    result = sorted(list(mr_set))
    print(f"Found {len(result)} unique Material Requisition numbers.", flush=True)
    return result


def find_element_in_frames(page, selector, timeout=10000):
    """Search for selector in main page and all child frames."""
    start_time = time.time()
    while time.time() - start_time < timeout / 1000.0:
        try:
            el = page.query_selector(selector)
            if el and el.is_visible():
                return el
        except Exception:
            pass
        try:
            for frame in page.frames:
                try:
                    el = frame.query_selector(selector)
                    if el and el.is_visible():
                        return el
                except Exception:
                    pass
        except Exception:
            pass
        time.sleep(0.5)
    return None


def count_grid_rows(page):
    """Count how many document rows exist in the Assai docsGrid."""
    max_row = 0
    for frame in page.frames:
        try:
            for row_idx in range(1, 50):
                cell = frame.query_selector(f"#docsGrid-cell-{row_idx}-0")
                if cell:
                    max_row = row_idx
                else:
                    break
        except Exception:
            pass
    return max_row


def get_cell_text(page, row_idx, col_idx):
    """Get text content from a specific grid cell."""
    for frame in page.frames:
        try:
            cell = frame.query_selector(f"#docsGrid-cell-{row_idx}-{col_idx}")
            if cell:
                return cell.inner_text().strip()
        except Exception:
            pass
    return ""


def get_grid_cell_element(page, row_idx, col_idx):
    """Get a grid cell element, checking all frames."""
    for frame in page.frames:
        try:
            cell = frame.query_selector(f"#docsGrid-cell-{row_idx}-{col_idx}")
            if cell:
                return cell
        except Exception:
            pass
    return None


def extract_pk_for_row(page, row_idx):
    """
    Extract pk_seq_nr for a grid row by intercepting the download POST request.
    Right-clicks the row, clicks 'Загрузить публикацию', captures the POST body,
    then aborts the actual download.

    Returns pk_seq_nr string or None.
    """
    captured = {"pk_seq_nr": None, "entt_seq_nr": None}

    def intercept_download(route, request):
        """Intercept the POST to download.aweb and extract pk_seq_nr."""
        if "download.aweb" in request.url and request.method == "POST":
            body = request.post_data or ""
            params = parse_qs(body)
            captured["pk_seq_nr"] = params.get("pk_seq_nr", [None])[0]
            captured["entt_seq_nr"] = params.get("entt_seq_nr", [None])[0]
            # Abort the request - we only need the parameters
            route.abort()
        else:
            route.continue_()

    # Set up interception
    page.route("**/download.aweb", intercept_download)

    try:
        # Find the cell
        cell = get_grid_cell_element(page, row_idx, 0)
        if not cell:
            # Try img inside
            for frame in page.frames:
                try:
                    cell = frame.query_selector(f"#docsGrid-cell-{row_idx}-0 > img")
                    if cell:
                        break
                    cell = frame.query_selector(f"#docsGrid-cell-{row_idx}-0")
                    if cell:
                        break
                except Exception:
                    pass

        if not cell:
            return None

        # Right-click
        cell.click(button="right")
        page.wait_for_timeout(300)

        # Find "Загрузить публикацию" (PDF publication = 1st context menu item)
        ctx_selectors = [
            "#ctxMenu0download_publication",
            "[id*='download_publication']",
            "td:has-text('Загрузить публикацию')",
            "tr:has-text('Загрузить публикацию')",
            "span:has-text('Загрузить публикацию')",
            "text=Загрузить публикацию",
        ]

        ctx_item = None
        for sel in ctx_selectors:
            try:
                ctx_item = find_element_in_frames(page, sel, timeout=500)
                if ctx_item:
                    break
            except Exception:
                pass

        if not ctx_item:
            # Retry with dispatch
            try:
                cell.dispatch_event("contextmenu")
                page.wait_for_timeout(300)
                for sel in ctx_selectors:
                    try:
                        ctx_item = find_element_in_frames(page, sel, timeout=500)
                        if ctx_item:
                            break
                    except Exception:
                        pass
            except Exception:
                pass

        if not ctx_item:
            print(f"    [WARNING] 'Загрузить публикацию' not found for row {row_idx}", flush=True)
            try:
                page.keyboard.press("Escape")
            except Exception:
                pass
            return None

        # Click it - the intercept will capture pk_seq_nr and abort the download
        try:
            ctx_item.click(force=True)
        except Exception:
            try:
                ctx_item.click()
            except Exception:
                pass

        page.wait_for_timeout(500)

    finally:
        # Remove the route interception
        page.unroute("**/download.aweb")

    return captured.get("pk_seq_nr")


def run_indexer():
    mr_numbers = get_unique_requisitions()

    # Results: (mr_num, doc_code, doc_title, pk_seq_nr, row_index)
    results = []
    stats = {"success": 0, "no_results": 0, "errors": 0}

    print("\nStarting Google Chrome with persistent session...", flush=True)
    user_data_dir = os.path.abspath(os.path.join(TAG_EXTRACTOR_DIR, "chrome_user_data"))
    os.makedirs(user_data_dir, exist_ok=True)

    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            user_data_dir=user_data_dir,
            channel="chrome",
            headless=False,
            slow_mo=0,
            args=["--start-maximized"],
            accept_downloads=True,
            viewport=None
        )
        page = context.pages[0] if context.pages else context.new_page()

        print("Navigating to Assai Web...", flush=True)
        page.goto(
            "https://assai.silleno.kz/AWSilleno/forward.aweb?page=root/body&subclass_type=DES_DOC&qsEntity=DOCS",
            wait_until="networkidle"
        )

        # Check if logged in
        search_box = find_element_in_frames(page, "#quickSearchText", timeout=5000)
        if not search_box:
            print("\n========================================================", flush=True)
            print("[ACTION REQUIRED] Please log into Assai in Chrome window.", flush=True)
            print("The script will automatically continue once logged in.", flush=True)
            print("========================================================\n", flush=True)
            while True:
                search_box = find_element_in_frames(page, "#quickSearchText", timeout=3000)
                if search_box:
                    break
                time.sleep(1)

        print("Assai session ready!\n", flush=True)

        for idx, mr_num in enumerate(mr_numbers, 1):
            print(f"\n[{idx}/{len(mr_numbers)}] Processing MR: {mr_num}", flush=True)

            try:
                # 1. Type MR into search
                sb = find_element_in_frames(page, "#quickSearchText", timeout=5000)
                if not sb:
                    print("  [ERROR] Search box not found.", flush=True)
                    stats["errors"] += 1
                    continue
                sb.fill("")
                sb.fill(mr_num)

                # 2. Click Search
                btn = find_element_in_frames(page, "#quickSearchBar button, button:has-text('Поиск')", timeout=3000)
                if btn:
                    btn.click()
                else:
                    page.keyboard.press("Enter")

                page.wait_for_timeout(500)

                # 3. Count rows
                total_rows = count_grid_rows(page)
                if total_rows == 0:
                    page.wait_for_timeout(1000)
                    total_rows = count_grid_rows(page)

                if total_rows == 0:
                    print(f"  No documents found for {mr_num}", flush=True)
                    stats["no_results"] += 1
                    continue

                print(f"  Found {total_rows} document row(s).", flush=True)

                # 4. For each row: get doc info + pk_seq_nr
                mr_ok = False
                for row_idx in range(1, total_rows + 1):
                    # Scrape document code and title from grid columns
                    doc_code = get_cell_text(page, row_idx, 1) or get_cell_text(page, row_idx, 2)
                    doc_title = get_cell_text(page, row_idx, 3) or get_cell_text(page, row_idx, 2)

                    # Extract pk_seq_nr via request interception
                    pk = extract_pk_for_row(page, row_idx)

                    if pk:
                        print(f"    Row {row_idx}: pk_seq_nr={pk}, doc={doc_code}", flush=True)
                        results.append((mr_num, doc_code, doc_title, pk, str(row_idx)))
                        mr_ok = True
                    else:
                        print(f"    Row {row_idx}: Failed to get pk_seq_nr, doc={doc_code}", flush=True)
                        results.append((mr_num, doc_code, doc_title, "", str(row_idx)))

                    page.wait_for_timeout(200)

                if mr_ok:
                    stats["success"] += 1
                else:
                    stats["errors"] += 1

            except Exception as e:
                print(f"  [ERROR] Failed processing {mr_num}: {e}", flush=True)
                stats["errors"] += 1
                continue

        print("\nClosing browser...", flush=True)
        context.close()

    # Write index CSV
    print(f"\nWriting {len(results)} records to {OUTPUT_CSV_PATH}...", flush=True)
    with open(OUTPUT_CSV_PATH, 'w', newline='', encoding='utf-8-sig') as f:
        writer = csv.writer(f, delimiter=';')
        writer.writerow(["MR Number", "Document Code", "Document Title", "pk_seq_nr", "Row Index"])
        for mr, doc_code, doc_title, pk, row_i in results:
            writer.writerow([mr, doc_code, doc_title, pk, row_i])

    # Summary
    print("\n========================================================", flush=True)
    print("ASSAI DOCUMENT INDEX SUMMARY", flush=True)
    print("========================================================", flush=True)
    print(f"Total MRs processed:     {len(mr_numbers)}", flush=True)
    print(f"MRs with docs indexed:   {stats['success']}", flush=True)
    print(f"MRs with no results:     {stats['no_results']}", flush=True)
    print(f"MRs with errors:         {stats['errors']}", flush=True)
    print(f"Total document records:  {len(results)}", flush=True)
    print(f"Index saved to:          {OUTPUT_CSV_PATH}", flush=True)
    print("========================================================", flush=True)


if __name__ == "__main__":
    run_indexer()
