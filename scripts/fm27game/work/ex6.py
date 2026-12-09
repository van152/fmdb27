import sys; sys.path.insert(0,r'<fm27game>/lib')
import live_mem as lm
p=lm.Proc.by_name('fm.exe')
for a in (0x8248a57cd5,0x8248a5dac1,0x8248a5db04,0x8248a5db0f,0x8248a5dbda,0x82507a93b0,0x81bb1151b0,0x82504b9f20):
    print('=====',hex(a))
    print(p.read(a-0x30,0x90))
