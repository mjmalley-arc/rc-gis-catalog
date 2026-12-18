# ArcGIS Online Notebook: weekly link check + thumbnails + digest for RC_GIS_Catalog
# Run as a scheduled Notebook task (Notebook > Tasks > weekly).
# Needs the fields LinkStatus (string), LinkChecked (date) and attachments enabled on the table.

import os, re, datetime, requests
from arcgis.gis import GIS

gis = GIS("home")
os.makedirs("/arcgis/home/thumbs", exist_ok=True)
CATALOG_ITEM_ID = "e3a37aad823b4230977669cb21a635a1"  # RC_GIS_Catalog_Container
NOTIFY_GROUP_ID = ""          # optional: group whose members get the weekly digest by email
AUTO_DELETE_AFTER_DAYS = None  # e.g. 30 to delete items whose link stays Broken that long; None = only flag
STALE_DAYS = 180

item = gis.content.get(CATALOG_ITEM_ID)
table = next(t for t in item.tables if t.properties.name == "RC_GIS_Catalog")  # not the Notes table
rows = table.query(where="1=1", out_fields="*", return_geometry=False).features
now = datetime.datetime.now(datetime.timezone.utc)
AGOL_ID = re.compile(r"(?:id=|appid=|/items/|/datasets/|/stories/|/experience/|/dashboards/)([0-9a-f]{32})", re.I)


def check(url):
    """Return OK / Broken / Redirect / Login for a URL."""
    m = AGOL_ID.search(url or "")
    if m and ("arcgis.com" in url or "redcross.org" in url):
        try:
            it = gis.content.get(m.group(1))
            return ("OK" if it else "Broken"), it
        except Exception:
            return "Login", None  # shared outside what this account can see
    try:
        r = requests.get(url, timeout=20, allow_redirects=True, stream=True,
                         headers={"User-Agent": "Mozilla/5.0 (catalog link check)"})
        if r.status_code in (401, 403):
            return "Login", None
        if r.status_code >= 400:
            return "Broken", None
        if "sharepoint.com" in r.url and "login" in r.url.lower():
            return "Login", None
        return ("Redirect" if r.history and r.url.split("?")[0] != url.split("?")[0] else "OK"), None
    except requests.RequestException:
        return "Broken", None


updates, broken, stale, to_delete = [], [], [], []
for f in rows:
    a = f.attributes
    status, agol_item = check(a["PrimaryURL"])
    # While a link stays Broken, LinkChecked keeps the date it first broke
    still_broken = status == "Broken" and a.get("LinkStatus") == "Broken" and a.get("LinkChecked")
    stamp = a["LinkChecked"] if still_broken else int(now.timestamp() * 1000)
    updates.append({"attributes": {"OBJECTID": a["OBJECTID"], "LinkStatus": status, "LinkChecked": stamp}})
    if status == "Broken":
        broken.append(a["Title"])
        if AUTO_DELETE_AFTER_DAYS and still_broken:
            first = datetime.datetime.fromtimestamp(a["LinkChecked"] / 1000, datetime.timezone.utc)
            if (now - first).days >= AUTO_DELETE_AFTER_DAYS:
                to_delete.append(a["OBJECTID"])
    seen = a.get("LastVerified") or a.get("EditDate")
    if seen and (now - datetime.datetime.fromtimestamp(seen / 1000, datetime.timezone.utc)).days > STALE_DAYS:
        stale.append(a["Title"])
    # Thumbnail: copy the ArcGIS item's own thumbnail if the record has no attachment yet
    if agol_item is not None and agol_item.thumbnail:
        try:
            if not table.attachments.get_list(a["OBJECTID"]):
                path = agol_item.download_thumbnail(save_folder="/arcgis/home/thumbs")
                table.attachments.add(a["OBJECTID"], path)
        except Exception as e:
            print("thumb skipped", a["Title"], e)

for i in range(0, len(updates), 100):
    table.edit_features(updates=updates[i:i + 100])
if to_delete:
    table.edit_features(deletes=",".join(map(str, to_delete)))

summary = (f"Catalog weekly check: {len(rows)} items, {len(broken)} broken links, "
           f"{len(stale)} not confirmed in {STALE_DAYS} days, {len(to_delete)} deleted.\n\n"
           "Broken:\n- " + "\n- ".join(broken or ["none"]))
print(summary)
if NOTIFY_GROUP_ID:
    grp = gis.groups.get(NOTIFY_GROUP_ID)
    grp.notify(users=grp.get_members()["users"], subject="Mapping resource catalog: weekly check",
               message=summary.replace("\n", "<br>"), method="email")
