import json,re,sys,csv
from urllib.parse import urlparse
d=json.load(open(sys.argv[1]))
TOPIC_KEEP={'Census and Addresses':'Census & Addresses','DRO and Damage':'Damage Assessment','Drought':'Drought','Flooding':'Flooding','Geocoding':'Geocoding','Geopolitical':'Boundaries & Geography','Home Fire':'Home Fire','Power Outage':'Power Outage','Road Closures':'Road Closures','Weather':'Weather','Wildfire':'Wildfire'}
KW=[ # (topic, regex on title+summary+tags+description)
 ('Hurricane & Tropical',r'hurrican|tropical|typhoon|cyclone|hurrevac'),
 ('Imagery & Remote Sensing',r'imagery|remote sensing|satellite|modis|viirs|firms'),
 ('Training & Guides',r'training|tutorial|presentation|guide|slide deck|powerpoint|quick start|introduction'),
 ('Flooding',r'flood|inundation|river gu|stream g'),
 ('Wildfire',r'wildfire|wildland|fire perimeter|firemapper'),
 ('Damage Assessment',r'damage|hazus|crisis cleanup|disaster imagery|disaster response|resilien'),
 ('Severe Weather',r'tornado|severe weather|storm prediction|convective|lightning|radar'),
 ('Weather',r'weather|forecast|nws\b|noaa'),
 ('Census & Addresses',r'census|address|building footprint|housing'),
 ('Boundaries & Geography',r'boundar|territor|tiger|national grid|county warning'),
 ('Earthquake',r'earthquake'),
]
def src(x):
  u=(x['PrimaryURL'] or '').lower(); host=urlparse(u).netloc; t=' '.join(str(x[k] or '') for k in ('Title','Summary','Tags','Description')).lower()
  if x['Category']=='Red Cross' or 'redcross' in host or host.startswith('arc-nhq') and ('red cross' in t or 'arc ' in t or 'worksites' in t or 'dra ' in t or 'master' in t): return 'Red Cross'
  if x['Category']=='FEMA' or 'fema' in host or 'fema' in t[:200] and 'hazus' in t: return 'FEMA'
  if x['Category']=='ESRI' or 'esri.com' in host or 'livingatlas' in host or host=='www.arcgis.com' or host=='storymaps.arcgis.com' and 'esri' in t: return 'Esri'
  if any(k in host for k in ('noaa','weather.gov','nhc','spc.')) or 'noaa' in t or 'nws' in t or 'national weather service' in t: return 'NOAA / NWS'
  if 'census' in host or 'census' in t: return 'US Census'
  if 'usgs' in t or 'nationalmap' in host: return 'USGS'
  if 'nasa' in host or 'nasa' in t: return 'NASA'
  if 'nifc' in host or 'inciweb' in host or 'interagency' in t: return 'Federal - Other'
  if re.search(r'511|dot\b|illinois|nebraska|iowa|missouri|minnesota|washington state|il dnr|state dept',t): return 'State / Local'
  if 'fema' in t: return 'FEMA'
  return 'Other / Commercial'
out=[]
for x in d:
  t=' '.join(str(x[k] or '') for k in ('Title','Summary','Tags','Description')).lower()
  topics=[]
  if x['Category'] in TOPIC_KEEP: topics.append(TOPIC_KEEP[x['Category']])
  for tp,rx in KW:
    if re.search(rx,t) and tp not in topics: topics.append(tp)
  if 'Severe Weather' in topics or 'Hurricane & Tropical' in topics:
    if 'Weather' in topics and x['Category']!='Weather': topics.remove('Weather')
  topics=topics[:3] or ['Multi-hazard']
  s=src(x)
  out.append({'OBJECTID':x['OBJECTID'],'Title':(x['Title'] or '').strip(),'PrimaryURL':(x['PrimaryURL'] or '').strip(),'Summary':(x['Summary'] or '').strip(),
   'Description':(x['Description'] or '').strip(),'Tags':(x['Tags'] or '').strip(),'ItemType':x['ItemType'],'Topics':', '.join(topics),'Source':s,
   'AccessLevel':x['Access Level'],'ReviewStatus':x['Review Status'],'OldCategory':x['Category'],'IsActive':x['Is Active'],
   'GlobalID':x['GlobalID'],'CreationDate':x['CreationDate'],'Creator':x['Creator'],'EditDate':x['EditDate'],'Editor':x['Editor'],
   'LastVerified':None,'VerifiedBy':None,'LinkStatus':None,'LinkChecked':None})
json.dump(out,open(sys.argv[2],'w'),indent=0)
w=csv.writer(open(sys.argv[3],'w',newline=''))
w.writerow(['OBJECTID','Title','OldCategory','NewTopics','NewSource','PrimaryURL'])
for o in out: w.writerow([o['OBJECTID'],o['Title'],o['OldCategory'],o['Topics'],o['Source'],o['PrimaryURL']])
import collections
print(collections.Counter(o['Source'] for o in out))
print(collections.Counter(t for o in out for t in o['Topics'].split(', ')))
