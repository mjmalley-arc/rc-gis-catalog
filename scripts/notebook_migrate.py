# ArcGIS Online Notebook: migrate RC_GIS_Catalog to the new catalog schema.
#
# What it does (each step is safe to re-run):
#   1. (optional) makes a COPY of the catalog service to test on
#   2. adds the new fields to the catalog table: Topics, Source, LastVerified, VerifiedBy, LinkStatus, LinkChecked
#   3. turns on attachments (thumbnails)
#   4. creates the RC_GIS_Catalog_Notes table (comments / problem reports)
#   5. fills Topics and Source from category-migration-draft.csv
# It never deletes anything. Category and IsActive stay until you remove them yourself after cutover.
#
# Before running: upload category-migration-draft.csv to the Notebook's Files (home folder).

from arcgis.gis import GIS
from arcgis.features import FeatureLayerCollection
import csv

gis = GIS("home")

SOURCE_ITEM_ID = "e3a37aad823b4230977669cb21a635a1"  # RC_GIS_Catalog_Container (item page URL, ?id=...)
MAKE_TEST_COPY = True        # True: work on a new copy. False: change the real table (do this only after the copy looks right)
COPY_NAME = "RC_GIS_Catalog_TEST"
MAPPING_CSV = "/arcgis/home/category-migration-draft.csv"
DRY_RUN = False              # True: only print what would change

# ---------- 1. pick the target ----------
src = gis.content.get(SOURCE_ITEM_ID)
if src is None:
    raise SystemExit(f"Item {SOURCE_ITEM_ID} not found: check SOURCE_ITEM_ID")
if MAKE_TEST_COPY:
    existing = gis.content.search(f'title:"{COPY_NAME}" AND owner:{gis.users.me.username}', item_type="Feature Service")
    if existing:
        target = existing[0]
    else:
        cat_id = next(i for i, t in enumerate(src.tables) if t.properties.name == "RC_GIS_Catalog")  # position in the list, not the layer ID
        target = src.copy_feature_layer_collection(service_name=COPY_NAME, layers=[], tables=[cat_id])
    print("Working on COPY:", target.title, target.homepage)
else:
    target = src
    print("Working on the REAL table:", target.title)

flc = FeatureLayerCollection.fromitem(target)
table = next(t for t in target.tables if t.properties.name.startswith("RC_GIS_Catalog") and "Notes" not in t.properties.name)
print("Catalog table:", table.url)
print("Copy this service URL into the app's LAYER setting:", flc.url)

# ---------- 2. new fields ----------
have = {f["name"] for f in table.properties.fields}
new_fields = [
    {"name": "Topics", "type": "esriFieldTypeString", "alias": "Topics", "length": 500, "nullable": True, "editable": True},
    # Source is free text (no domain) so any mapper can add a new source; the app suggests existing ones
    {"name": "Source", "type": "esriFieldTypeString", "alias": "Source", "length": 100, "nullable": True, "editable": True},
    {"name": "LastVerified", "type": "esriFieldTypeDate", "alias": "Last verified", "nullable": True, "editable": True},
    {"name": "VerifiedBy", "type": "esriFieldTypeString", "alias": "Verified by", "length": 128, "nullable": True, "editable": True},
    {"name": "LinkStatus", "type": "esriFieldTypeString", "alias": "Link status", "length": 20, "nullable": True, "editable": True},
    {"name": "LinkChecked", "type": "esriFieldTypeDate", "alias": "Link checked", "nullable": True, "editable": True},
]
todo = [f for f in new_fields if f["name"] not in have]
if todo and not DRY_RUN:
    print("Adding fields:", [f["name"] for f in todo], table.manager.add_to_definition({"fields": todo}))
else:
    print("Fields to add:", [f["name"] for f in todo] or "none")

# earlier versions gave Source a fixed list (domain); remove it so new sources can be added
src_field = next((f for f in table.properties.fields if f["name"] == "Source"), None)
if src_field and src_field.get("domain") and not DRY_RUN:
    print("Source list removed:", table.manager.update_definition({"fields": [{"name": "Source", "domain": None}]}))

# ---------- 3. attachments ----------
if not table.properties.get("hasAttachments") and not DRY_RUN:
    print("Attachments on:", table.manager.update_definition({"hasAttachments": True}))

# ---------- 4. Notes table ----------
if not any("Notes" in t.properties.name for t in target.tables) and not DRY_RUN:
    notes_def = {"tables": [{
        "name": "RC_GIS_Catalog_Notes", "type": "Table", "displayField": "NoteType",
        "objectIdField": "OBJECTID", "globalIdField": "GlobalID", "hasAttachments": False,
        "capabilities": "Query,Create,Update,Delete,Editing",
        "fields": [
            {"name": "OBJECTID", "type": "esriFieldTypeOID", "alias": "OBJECTID", "nullable": False, "editable": False},
            {"name": "GlobalID", "type": "esriFieldTypeGlobalID", "alias": "GlobalID", "length": 38, "nullable": False, "editable": False},
            {"name": "CatalogGlobalID", "type": "esriFieldTypeGUID", "alias": "Catalog item", "length": 38, "nullable": True, "editable": True},
            {"name": "NoteType", "type": "esriFieldTypeString", "alias": "Type", "length": 30, "nullable": True, "editable": True,
             "domain": {"type": "codedValue", "name": "RC_Catalog_NoteType", "codedValues": [{"name": v, "code": v} for v in
                        ["Comment", "Broken link", "Out of date", "Duplicate", "Wrong details", "Other"]]}},
            {"name": "NoteText", "type": "esriFieldTypeString", "alias": "Note", "length": 2000, "nullable": True, "editable": True},
            {"name": "Resolved", "type": "esriFieldTypeSmallInteger", "alias": "Resolved", "nullable": True, "editable": True, "defaultValue": 0},
            {"name": "CreationDate", "type": "esriFieldTypeDate", "alias": "CreationDate", "nullable": True, "editable": False},
            {"name": "Creator", "type": "esriFieldTypeString", "alias": "Creator", "length": 128, "nullable": True, "editable": False},
            {"name": "EditDate", "type": "esriFieldTypeDate", "alias": "EditDate", "nullable": True, "editable": False},
            {"name": "Editor", "type": "esriFieldTypeString", "alias": "Editor", "length": 128, "nullable": True, "editable": False},
        ],
        "editFieldsInfo": {"creationDateField": "CreationDate", "creatorField": "Creator",
                           "editDateField": "EditDate", "editorField": "Editor"},
    }]}
    print("Notes table:", flc.manager.add_to_definition(notes_def))
    target = gis.content.get(target.id)

# ---------- 5. fill Topics + Source ----------
table = next(t for t in target.tables if t.properties.name == table.properties.name)

# ---------- 4b. test copy: copy the rows over (copy_feature_layer_collection only copies the schema) ----------
if MAKE_TEST_COPY and table.query(where="1=1", return_count_only=True) == 0 and not DRY_RUN:
    src_tbl = next(t for t in src.tables if t.properties.name == table.properties.name)
    skip = {"OBJECTID", "GlobalID", "CreationDate", "Creator", "EditDate", "Editor"}
    adds = [{"attributes": {k: v for k, v in f.attributes.items() if k not in skip}}
            for f in src_tbl.query(where="1=1", out_fields="*", return_geometry=False).features]
    for i in range(0, len(adds), 100):
        res = table.edit_features(adds=adds[i:i + 100])
        print(f"copied rows batch {i // 100 + 1}: {sum(r['success'] for r in res['addResults'])} of {len(res['addResults'])}")
rows = {f.attributes["OBJECTID"]: f.attributes for f in table.query(where="1=1", out_fields="OBJECTID,Title,Topics,Source", return_geometry=False).features}
by_title = {(a["Title"] or "").strip().lower(): a for a in rows.values()}
updates, missing = [], []
with open(MAPPING_CSV, newline="", encoding="utf-8") as fh:
    for m in csv.DictReader(fh):
        a = rows.get(int(m["OBJECTID"]))
        if not a or (a["Title"] or "").strip().lower() != m["Title"].strip().lower():
            a = by_title.get(m["Title"].strip().lower())   # copies can renumber OBJECTIDs
        if not a:
            missing.append(m["Title"]); continue
        if a.get("Topics") or a.get("Source"):
            continue   # already filled (re-run, or edited by someone); leave it alone
        updates.append({"attributes": {"OBJECTID": a["OBJECTID"], "Topics": m["NewTopics"], "Source": m["NewSource"]}})

print(f"{len(updates)} rows to fill, {len(missing)} in the CSV not found in the table: {missing}")
if updates and not DRY_RUN:
    for i in range(0, len(updates), 100):
        res = table.edit_features(updates=updates[i:i + 100])
        bad = [r for r in res["updateResults"] if not r["success"]]
        print(f"batch {i // 100 + 1}: {len(res['updateResults']) - len(bad)} ok, {len(bad)} failed", bad[:3])
print("Done.")
