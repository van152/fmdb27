import csv,struct,sys
uids=[]
with open('runtime/db/basic_people.csv') as f:
    for r in csv.DictReader(f):
        uids.append((int(r['uid']),int(r['ca']),int(r['pa']),int(r['ptype'])))
print('uids',len(uids))
d=open('runtime/db/people_db.plain','rb').read()
print('size',len(d))
# find offsets of first 200 uids
offs=[]
found=0
for uid,ca,pa,pt in uids[:400]:
    p=struct.pack('<I',uid)
    i=d.find(p)
    if i>=0:
        offs.append((i,uid,ca,pa)); found+=1
print('found',found,'of 400')
for i in range(1,min(25,len(offs))):
    print(hex(offs[i][0]), offs[i][1], 'diff', offs[i][0]-offs[i-1][0])
