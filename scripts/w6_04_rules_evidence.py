"""Reviewed editor.exe evidence for W6-04. VAs are for the verified FM27 image only."""
import fm27_config as cfg

# Translation of the registered labels, not claims about undocumented runtime behavior.
ZH = dict(line.split(' ', 1) for line in '''mnsn 主阶段名称
dyom 月中日期
stgn 阶段名称引用
strl 球场规则
crk 当前排名
nmmt 比赛场数
id_2 标识符 2
id_1 标识符 1
przm 奖金
lwrk 排名下限
hgrk 排名上限
sbsn 子阶段名称
semt 种子分配方式
mtrl 比赛规则
ofsd 偏移日期
tvmt 比赛类型
ndow 新星期几
ntim 新开球时间
nmsn 下一阶段的主阶段名称
nmlg 回合数
subr 换人规则
hidl 最高联赛级别
igmt 忽略次要球队
nmxt 额外球队数
sche 赛程安排
btpl 底部名次
bsyo 基准年份偏移
sdfd 开始日期对应的比赛日
pref 处理提前结束
valu 值
nrpl 名额数
lrnk 败方排名级别
wrnk 胜方排名级别
drrl 抽签规则
ftac 去向操作
edfd 结束日期对应的比赛日
rank 排名级别
cmty 比较类型
tmPL 球队池
bsyi 基准年间隔
ctin 杯赛对阵索引
nxss 下一赛季
umox 使用最小值或最大值
rst1 预备队类型 1
uhtt 使用更高球队类型
sort 排序规则
srcc 搜索子赛事
mtdy 比赛日
styo 开始年份偏移
nrds 轮数
enmn 结束月份
stmn 开始月份
lfte 新去向
dats 日期列表
chcl 检查冲突
mxto 球队总数上限
nmrp 重赛次数
lsdi 最后日期索引
gpid 小组索引
enyo 结束年份偏移
srnd 共享轮次数据
SrTs 排列球队
fxds 比赛日期
ctmp 杯赛对阵映射
pvrn 上一轮名称
styr 开始年份
ttac 榜首球队为冠军
lcrl 地方区域列表
vlgr 有效规则
FBkt 首年备用球队
bkdw 备用星期几
atin 客队索引
spld 特殊日期
hcti 主队索引
qtsd 晋级球队的种子分配
dat2 日期 2
blpm 阻止延期比赛
ddsd 抽签日设为阶段设置日
spdO 特殊日期偏移
TiTu 使用的时间
fsdi 首个日期索引
ignt 忽略球队
hlct 主队上一场杯赛对阵
hlti 主队上一场杯赛对阵中的球队索引
iEsT 检查阶段是否为空
alct 客队上一场杯赛对阵
alti 客队上一场杯赛对阵中的球队索引
idts 忽略默认的球队排序
sqsr 阵容选择规则
fRlv 最终排名级别
nssn 下一阶段的子阶段名称
bnsc 禁赛范围
spst 球场
ind1 索引 1
sths 保存联赛历史
gmsb 禁赛场次
qurl 晋级
bktm 备用时间
nwdt 新日期
mxpl 最大名额数
nrdw 胜方进入的下一轮
wnpz 胜方奖金
CrTm 创建球队
sfar 阶段结束操作
relr 降级
nrdl 败方进入的下一轮
quty 晋级类型
mnpl 最小名额数
fxor 赛程顺序
iqum 资格赛
cnic 检查国家是否参加赛事
lspz 败方奖金
sed1 种子设定 1
sed2 种子设定 2
lgrl 联赛规则
tcpf 试训球员可参加正式比赛
usqn 使用球衣号码
frty 本年适用
ngrt 小组球队数
brpd 休赛期
osti 其他阶段索引
gnty 小组名称类型
gpdt 小组数据
grrl 小组规则
ngps 小组数量
enyr 结束年份
jcom 联合赛事
dtfl 日期标志
bsyr 基准年份
exlg 额外联赛比赛
sequ 顺序
edtv 结束段无转播比赛的日期数
CpTT 杯赛对阵球队
rats 小幅随机打乱球队
usRU 使用亚军
usTP 使用第三名
mnmt 最少比赛场数
mxmt 最多比赛场数
decd 决定日期
prmr 升级
accm 累计方式
ncmp 下一阶段赛事
cont 大洲引用
stdw 开始星期几
endw 结束星期几
lsdv 最后一级联赛
apmn 出场费
ofdi 日偏移的首个日期索引
oldi 日偏移的最后日期索引
dsbi 禁赛信息
HdRl 隐藏规则
rdci 红牌信息
rdcr 红牌规则
sfsr 用于直接红牌
srci 严重红牌信息
mxss 阵容人数上限
rvtm 对调球队
stfl 阶段标志
TtUl 可使用的时间列表
NDoW 下一个星期几
cts1 统计阶段 1 的球队
lgin 回合索引
rsvt 预备队
cdes 抽签环境规模
tppr 争冠附加赛
RkIn 排名球队信息
strs 保存赛果
sbty 子类型
shsn 保存联赛历史时保留阶段名称
sch? 安排赛程
dasn 球队不足时不添加阶段
pOsT 指定阶段的名次
vers 版本值
endm 结束日（每月）
stdm 开始日（每月）
ScQt 阶段结束操作的赛事晋级球队
rgdv 地区联赛
pris 将赛果处理至阶段
ReTT 预备队类型
fxri 赛程规则索引
stdr 开始日期规则
Per% 百分比
nmdt 日期数量
scnc 设置洲际杯赛
sqsv 阵容选择值
hdst 隐藏阶段
pare 上级赛事
pspl 名次附加赛
idwi 指定星期几时
CfOD 从其他日期计算
plyf 附加赛标志
NwTy 新闻类型
PrSt 职业状态
sr2c 需要检查的排序规则
ckcc 检查洲际杯赛
ckch 检查冠军归属
ckpr 检查升级
ckrl 检查降级
usfr 使用该轮的种子设定
rkli 排名级别信息
TetR 本轮参赛球队
ssti 第二阶段索引
aldt 备选日期
clyc 清除黄牌
tta1 视地区相同 1
tta2 视地区相同 2
snrp 球衣号码注册期
AlOO 允许退出
btpr 保级附加赛
lmhi 限制最高排名
lmlo 限制最低排名
rndt 随机打乱球队
fnlc 决赛阶段赛事
RLtm 现实球队
utic 在预备队杯赛中使用球队
aqtp 所有晋级球队参赛
tmor 球队顺序
wnty 窗口类型
srst 对阶段球队排序'''.splitlines())

# (function VA, immediate/call VA, exact decompilation fragment, interpretation)
RULE_SITES = {
    'mnsn': ('140029460', '1400294a8', 'sub_1405F71B0(v5, 1835955054)', 'Looks up key on a typed record; numeric getter and conditional string reconstruction coexist.'),
    'dyom': ('140028c60', '140028d6b', 'sub_1405F71B0(v15, 1685679981)', 'Accessed through a numeric getter alongside month in a date record.'),
    'strl': ('1401e9f00', '1401ea28f', 'sub_1405F6E00(v54, 1937011308, v53)', 'This writer emits a venue choice; this branch constructs strings, not a global integer enum proof.'),
    'crk': ('140161da0', '14016208c', 'sub_1405F6E00(v28, 1668442912, v26)', 'Emits u8 alongside the lower and upper rank keys.'),
    'nmmt': ('14016f5d0', '14016f947', 'sub_1405F6E00(v170, 1852665204, &v152)', 'This branch sources an unsigned word from object +224.'),
    'stgn': ('140601480', '1406014bf', 'sub_140600B70(v6, 1937008494, a2)', 'Serializes a database reference pair; table discriminator 23 at 0x140600d13; getter at 0x140601cd8 looks up the reference.'),
    'id_1': ('140029460', '140029628', 'sub_1405F6B80(v21, 1768185649, v15)', 'Copies first ID tag when present; specific domain depends on the containing record.'),
    'id_2': ('140029460', '140029660', 'sub_1405F6B80(v21, 1768185650, v17)', 'Copies second ID tag when present; specific domain depends on the containing record.'),
    'valu': ('14001a450', '14001a597', '1986096245, v44', 'Generic value slot (Boolean on this branch); not a fixed semantic domain.'),
    'CCin': ('140152b90', '14015308a', 'sub_1405F6E00(v109, 1128491374, v112)', 'u8 source at schedule record +40; start-date list consumer at 0x140e2d2a0. Name/domain held.'),
    'vers': ('14002a1f0', '14002aa0e', 'sub_1405F71B0(v52, 1986359923)', 'Reads numeric version slot and normalizes old value to 999 in this branch; not the container version.'),
}

# Format order, NOT the consumer's stack/struct order.
FIXTURE = [
    (0, 'i', 'team_a_id', 0, '0x140a3f895', '0x140a3fd70', 'First team reference; consumer can swap pair order in some branches.'),
    (4, 'i', 'team_b_id', 4, '0x140a3f895', '0x140a3fd96', 'Second team reference.'),
    (8, 'H', 'calendar_year', 14, '0x140a3f8a8', '0x140a3ffcf', 'Year used for calendar/leap calculation and object date.'),
    (10, 'h', 'kickoff_hhmm', 16, '0x140a3f8a8', '0x140a3ffd3', 'Decimal HHMM, not a packed minute count; 0 and -1 are handled by different default-time branches.'),
    (12, 'B', 'weekday_override', 18, '0x140a3f8a8', '0x140a3ffc1', '0 means no override; nonzero invokes weekday alignment and can select weekday kickoff defaults.'),
    (13, 'b', 'day_of_month', 19, '0x140a3f8a8', '0x140a3ffca', 'Day input is sign-extended and checked in the date constructor.'),
    (14, 'B', 'month', 20, '0x140a3f8a8', '0x140a3ffc5', 'Month index passed to the year/day/month constructor (observed 1–12).'),
    (15, 'i', 'venue_ref', 8, '0x140a3f8bb', '0x140bb0d24', 'On result/scheduled-pair path, -1 keeps the default object pointer; otherwise resolves a venue reference to fixture +40.'),
    (19, 'b', 'context_override', 21, '0x140a3f8ce', '0x140a3fd1c', '-1 falls back to caller context; passed to fixture object +63. Exact flag/domain unknown.'),
    (20, 'B', 'fixture_flag_byte', 22, '0x140a3f8ce', '0x140bb0ce1', 'Byte selects behavior via nonzero test and fixture vslot +200; individual bit meanings unknown.'),
    (21, 'B', 'sequence_byte', 23, '0x140a3f8ce', '0x140bb0cce', 'Copied to fixture +59; exact index domain and sentinel meaning held.'),
    (22, 'B', 'use_explicit_pair', 24, '0x140a3f8ce', '0x140a3fd31', 'Zero routes to alternate team scheduling, nonzero to explicitly specified team path. No bit mask on wire.'),
    (23, 'b', 'team_a_goals', 12, '0x140a3f8e4', '0x140bb0d93', 'Signed byte; -1 means no score. Results copy to FIXTURE_RESULT+100.'),
    (24, 'b', 'team_b_goals', 13, '0x140a3f8e4', '0x140bb0d9e', 'Signed byte; -1 means no score. Results copy to FIXTURE_RESULT+105.'),
]

# In the main metadata record, this is a2+offset, not a disk offset.
AOM_FIELDS = [
    ('handler_name', 'str32', 0, '0x140258c35', '0x140257baa', 'Interned type handler name. League update handler registers at 0x140c40a87.'),
    ('title', 'str32', 8, '0x140258c51', '0x140257bc8', 'Source UI text tiEB, normalized by sub_1408574F0 before assignment (0x140217900).'),
    ('description', 'str32', 16, '0x140258c6d', '0x140257be6', 'Source UI text deEB, copied into the metadata (0x140217900).'),
    ('aux_string', 'str32', 24, '0x140258c89', '0x140257c04', 'Unknown role; string slot copied by sub_140257D30. Empty in the reviewed samples need not mean reserved.'),
    ('flag_80', 'B', 80, '0x140258ca5', '0x140257c29', 'Unknown meaning; exact field width and object offset verified.'),
    ('flag_81', 'B', 81, '0x140258cbe', '0x140257c47', 'Unknown meaning; exact field width and object offset verified.'),
    ('word_40', 'Q', 40, '0x140258cd7', '0x140257c65', 'Unknown exact value domain; defaults to all ones in editor save initialization.'),
    ('word_32', 'Q', 32, '0x140258cf0', '0x140257c83', 'Unknown exact value domain; defaults to all ones; +32 is compared to a selector in 0x14025c0e0.'),
    ('profile_string', 'str32', 48, '0x140258d05', '0x140257c9a', 'Source is current handler context via its +56 vslot (0x140217900); observed as author/machine-style display text.'),
]

EDST_GROUPS = {
    'root': [1, 2, 4, 8, 16, 1024, 32, 64, 128, 4096, 0x10000000, 0x20000, 0x8000000, 2048, 512],
    'Division Levels': [0x40000, 0x80000, 0x100000, 0x200000, 0x400000, 0x800000],
    'Test Old Savegames': [256],
    'Test Old Databases': [0x10000],
    'Years': [0x2000, 0x4000, 0x8000],
}
