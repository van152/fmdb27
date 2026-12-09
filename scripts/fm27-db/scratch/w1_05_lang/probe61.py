exec(open('scratch/w1_05_lang/probe46.py',encoding='utf-8').read().split("en=get(8,3)")[0])
lids=[2,6,7,8,10,11,12,15,16,17,18,19,21,22,24,25,30,32,58,78,1000000,1000001,1000002,1000003,1000004]
T={tid:{lid:get(lid,tid) for lid in lids} for tid in (9,3,25,21,2)}
SPEC=[(9,765,'England'),(9,796,'Spain'),(9,110,'China PR'),(9,1651,'Brazil'),(9,1649,'Argentina'),
      (3,680,'Man Utd'),(3,1736,'R. Madrid'),(3,1708,'Barcelona'),(3,915,'Bayern'),(3,676,'Liverpool'),
      (25,11,'Premier League'),(25,1301394,'UCL'),(25,22,'Bundesliga'),(25,32,'Serie A'),
      (21,1056,'Bernabeu'),(21,1040,'Camp Nou'),(21,680,'Old Trafford'),(21,676,'Anfield'),
      (2,100062,'Manchester'),(2,100023,'London'),(2,341,'Madrid')]
for tid,uid,label in SPEC:
    row={lid:T[tid][lid].get(uid) for lid in lids}
    print(f'-- t{tid} uid {uid} ({label})')
    for lid in (8,1000002,1000003,16,17,24,11,10,21):
        v=row[lid]
        print(f'   {lid:>8} {v[0] if v else None}')
