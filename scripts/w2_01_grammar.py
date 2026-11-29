"""FM27 v4000 variable-row wire programs, excluding flag and identity."""
import fm27_config as cfg

S = 's'
B,H,I,Q = 1,2,4,8


def vec(width,*body):
    return ('v',width,body)


def gate(width,test,*body):
    return ('if',width,((test,body),))


def held(va):
    return ('held',va)


def zero(width,va):
    return gate(width,'!= 0',held(va))


# editor.exe 0x140f8c2e0, current revision: legacy name reads are absent.
LOCAL_AREA = (S,B,vec(I,B),B,B,vec(I,I),I,vec(I,I),vec(I,I),I,vec(I,Q))
# TEAM_BASE 0x140be82d0, TEAM 0x140a999b0, NATIONAL_TEAM 0x140f9d460.
TEAM = (B,B,H)+(I,)*6+(B,I,vec(H,I),I,I)+(B,)*5+(I,B)+(B,)*6+(I,S,B,S,B)
NATIONAL = (I,I,I,B)+(I,)*7+(B,)*8+(I,vec(-B,B,I,I,B))+TEAM
# HALL_OF_FAME 0x140ff4f60 -> 0x140ff52a0; MEDIA 0x140fc61d0.
HOF = (I,I,S,S,S,I,vec(I,I,I,H,vec(I,H)))
MEDIA = (I,B,vec(I,B,Q,B))
# 0x140abd160; elements 0x1414bb0a0, 0x140ad8fb0, 0x1414b9e20.
NATION_COMMON = (B,I,I,I,I,B,B,I,B,vec(-B,I,B),vec(I,*(I,)*7),vec(I,*(I,)*7),vec(I,I,I,I))
NATION_NEW = (B,)*11
NATION_HEAD = (I,vec(H,I),vec(I,I),vec(-H,B,S,S,S,S,I,I,I,I,I))
NATION_SRV = NATION_HEAD+(I,)*12+(vec(I,B,I,I,I,H,B,B,I,B,B,H),vec(I,I,I,I),vec(I,B,I,I,B,B,B,B,B))
# 0x140fa7cf0 -> 0x14058bfe0 / 0x140fa9ce0 / 0x140faa5a0.
REF = vec(I,I)
TRADE_A = vec(I,B,I,B,B,B,I,B,H)
TRADE_B = vec(I,B,I,I,B,B)
TRADE = (I,I,REF,REF,REF,REF,I,I,TRADE_A,TRADE_B,TRADE_A,TRADE_B)
# 0x140fb5450 / 0x140fb4330 -> 0x140fb4dd0.
FAN = (I,I)+(B,)*11+(H,B,vec(-H,I,B),I)
WEATHER = (S,S,S,S,I,vec(I,B,H,I))
# 0x140f8b760 (flag 12) wraps 0x1408c9f00 with a single u32.
CLUB_CLIENT = (I,)*5+(6,S,S,B,H)
# 0x140fbae90 -> 0x141529f20 / 0x140f01bb0 -> 0x14078eba0.
NESTED_REF = ('if',H,(('== 65534',(I,)),))
FUTURE_REF = ('if',B,(('== 0',(NESTED_REF,)),('!= 0',(
    ('if',H,(('== 65534',(I,I,I)),('< 65534',(I,I)))),)),))
FUTURE = (I,)*6+(B,I,B,H,vec(-H,*(I,)*8,B,I,I,B),B,B,B,Q,
    vec(B,H,I,10,B,9,I,B),vec(I,H,FUTURE_REF,I,B),B)
# 0x140fae700 -> 0x140f74b90 -> 0x141529ad0 (current version).
LOAN = (I,)*6+(B,I,I,B,I,Q,B,I,I,H,I,B,I)
PAST = (I,)*5+(B,B,B,vec(B,*FUTURE),gate(B,'== 1',*LOAN))
# 0x140ad46f0 common block and 0x1414bcbe0/0x1414bcce0/0x1414bcdc0.
NTC_COMMON = (I,)+(B,)*7+(I,)+(B,)*5+(
    vec(-B,I,B,B,B,B,B),vec(-B,I,B,B,B,B),vec(-B,I,B,B,B,B),H,H,H,H)
# TEAM_CONTAINER 0x140a69b90, current version/revision.
CONTAINER = (B,H,vec(B,I),vec(B,I),vec(-B,I),vec(-B,I),vec(B,I),
             vec(B,Q,Q),vec(H,I,I,Q,H,I,I,B,B))
CLUB_HEAD = CLUB_CLIENT[:-2]
CLUB = CLUB_HEAD+(B,H,I,B,vec(-B,I),
    ('if',B,(('== 0',(I,B,3,13,I,20)),('== 1',(held('CLUB_FINANCE slot 4 via 0x1408c9f00'),)))),
    vec(-B,B,B,I,I,B,I,H,B,B,H,I),vec(-B,B,B,Q,H),H,I)+CONTAINER
# NATIONAL_TEAM_CONTAINER 0x140ad46f0 -> 0x140f31610 / 0x1410e0730.
PREF = ('if',B,(
    ('>= 0',(S,S,S,H,B,H,I,I)),('>= 2',(I,vec(I,B,I,H),B,I)),
    ('>= 0',(B,B,B,B)),('>= 5',(B,I)),('>= 0',(H,H,H,H,B,B,B,I,I)),
    ('>= 3',(B,)),('>= 4',(B,)),('>= 6',(B,))))
TAGGED_ITEM = ('tag',-H,(('>= -32768',(I,B,B)),('< 2',(B,)),('>= 2',(H,)),('>= -32768',(B,B))))
TAGGED = (I,vec(I,TAGGED_ITEM))
NTC_PREFIX = (H,I,I,I,vec(-I,I,I),I,H,I,H,I,B,I,H,I,H,I,
    zero(I,'0x1408c1700'),zero(I,'0x1408c1960'),vec(I,H),vec(I,I),vec(-B,I)) + (vec(-B,I),)*20 + (
    vec(-H,I),vec(-H,PREF),vec(-H,PREF),gate(B,'!= 0',B,vec(I,B,I,I)),vec(-H,I,H,B,B,B),
    zero(I,'0x140af3240'),zero(I,'0x140af3240'),vec(-H,I,I,I,B,B),vec(I,B,B,I,B,B,B,B),
    B,I,gate(B,'== 1',*TAGGED))
NTC_TAIL = (I,)*7+(B,I,B,H,B)+(vec(B,I),)*3+(B,)*13+(I,I,H,B,B,H)+CONTAINER
# COMP 0x140811a00 -> 0x1407ee200; nested tagged record / history helpers.
D = (I,I,B,B,I,B)
STATA = (B,)*8
STATB = ('if',B,(('< 2',(B,)*12),('== 2',(B,)*14),('>= 3',(B,)*15)))
NAMES = ('if',B,(('>= 0',(B,B,B,B)+STATA+(STATB,B,I,I)),('== 4',(S,S))))
COMP = (B,B,B,H,H,H,H,H,B,NAMES)+(I,)*4+(H,H,I,B,H,H,H,Q,Q,Q,
    vec(I,H),gate(B,'== 1',held('0x1410d6410')),I,B,B,B,B,gate(B,'== 1',zero(I,'0x1408c1960')),
    vec(-I,B,I,H,B,B),gate(B,'== 1',*TAGGED),
    gate(B,'!= 0',B,vec(I,B,B,vec(I,B,B,B,B,I,I))),
    gate(B,'== 1',B,*((B,)*24)),B,gate(B,'== 1',*D),gate(B,'== 1',*D),vec(-H,B,H,H),
    zero(B,'0x1410e3aa0'),I,H,H,H,H,H,I,I,I,I,gate(B,'== 1',H),I,I,B,B,B)

PROGRAMS = {
    ('server',7):{0:LOCAL_AREA+(B,B,I,vec(B,I),vec(I,I),B)},
    ('client',7):{0:LOCAL_AREA+(vec(I,I),B)},
    ('client',3):{0:CLUB_CLIENT,12:(I,)+CLUB_CLIENT},
    ('server',32):{0:FUTURE}, ('server',71):{0:PAST},
    ('server',3):{0:CLUB,12:(I,)+CLUB},
    ('server',25):{0:COMP},
    ('client',9):{0:NTC_COMMON+(B,H)},
    ('server',9):{0:NTC_PREFIX+NTC_COMMON+NTC_TAIL},
    ('server',24):{10:TEAM,11:NATIONAL},
    ('server',36):{0:HOF}, ('server',59):{0:MEDIA}, ('server',72):{0:TRADE},
    ('client',10):{0:NATION_COMMON+NATION_NEW},
    ('server',10):{0:NATION_SRV+NATION_COMMON+(I,)*10+(H,B)+NATION_NEW},
}
for arch in ('server','client'):
    PROGRAMS[arch,41] = {0:WEATHER}
    PROGRAMS[arch,47] = {0:FAN}
