import struct, json
from pathlib import Path
d=Path('tracks/t11_unity_serialized/cab_sample.bin').read_bytes()
COMMON = ["AABB","AnimationClip","AnimationState","AnimationStateMachine","AnimatorController","AnimatorOverrideController","AnimationClipBindingConstant","AnimationClipOverride","AnimationEvents","Animations","Animator","AnimatorControllerLayer","AnimatorControllerParameter","AnimatorStateMachine","AnimatorStateTransition","AnimationState","AnimationClip","AnimationClipSettings","AnimationUtility","AnimatorController","AnimatorOverrideController","AnimationEvent","AnimationCurve","AnimationKeyframes","AnimationClip","AnimationType","AnimationBlendMode","AnimationClipSettings","AnimationClipConstant","AnimationState","AnimationStateMachine","AnimatorCondition","AnimatorTransition","AnimatorStateTransition","AnimatorLogicUnit","Avatar","AvatarConstant","AvatarSkeleton","AvatarUpperBodyMask","AvatarBodyMask","AvatarHand","AvatarFingers","AvatarIK","AvatarGoal","AvatarMask","AvatarSetup","AvatarSkeleton","AvatarTarget","AvatarBone","AvatarLimb","AvatarLeg","AvatarArm","AvatarFinger","AvatarHand","AvatarHead","AvatarTorso","AvatarBodyPart","AvatarConstraint","AvatarCollider","AvatarJoint","AvatarMuscle","AvatarHumanoid","AvatarRig","AvatarPose","AvatarClip","AvatarController"]
# placeholder; print raw offsets
o=d.index(b'\0',48)+1
print('unity',d[48:o])
o+=4; ett=d[o];o+=1; tc=struct.unpack_from('<i',d,o)[0];o+=4
print('ett',ett,'types',tc,'o',o)
def read_i32(data,o): return struct.unpack_from('<i',data,o)[0]
def read_u16(data,o): return struct.unpack_from('<H',data,o)[0]
def read_u8(data,o): return data[o]
for ti in range(tc):
 cls=read_i32(d,o);o+=4
 stripped=d[o];o+=1
 si=struct.unpack_from('<h',d,o)[0];o+=2
 hashb=d[o:o+16];o+=16
 print('TYPE',ti,'class',cls,'stripped',stripped,'si',si,'hash',hashb.hex(),'treeat',o)
 nn=read_i32(d,o);o+=4
 ss=read_i32(d,o);o+=4
 print(' nodes',nn,'stringsize',ss)
 filt=read_i32(d,o);o+=4
 print(' filter size',filt,'bytes',d[o:o+filt].hex())
 o+=filt
 nodes=[]
 for ni in range(nn):
  s=o
  ver=read_u16(d,o);o+=2
  lev=read_u8(d,o);o+=1
  flags=read_u8(d,o);o+=1
  toff=read_u16(d,o);o+=2
  noff=read_u16(d,o);o+=2
  bs=read_i32(d,o);o+=4
  idx=read_i32(d,o);o+=4
  meta=read_i32(d,o);o+=4
  nodes.append((ver,lev,flags,toff,noff,bs,idx,meta))
  print('  N',ni,'off',s,'ver',ver,'lev',lev,'flags',hex(flags),'t',hex(toff),'n',hex(noff),'size',bs,'idx',idx,'meta',hex(meta))
 buf=d[o:o+ss];o+=ss
 print(' stringbuf',repr(buf[:300]))
 print(' END TYPE',o)
print('after types',o,d[o:o+120].hex(' '))
