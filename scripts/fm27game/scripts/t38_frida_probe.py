import frida, sys, json
pid = int(sys.argv[1]) if len(sys.argv) > 1 else None
dev = frida.get_local_device()
if pid is None:
    pid = [p.pid for p in dev.enumerate_processes() if p.name.lower() == "fm.exe"][0]
s = dev.attach(pid)
sc = s.create_script("""
rpc.exports = {
  mods: function(){ return Process.enumerateModules().filter(m=>/game_plugin|GameAssembly|fm\\.exe|simatch/i.test(m.name)).map(m=>({n:m.name,b:m.base,s:m.size})); },
  arch: function(){ return Process.arch + ' ' + Process.pointerSize; }
};
""")
sc.load()
print(pid, sc.exports_sync.arch())
print(json.dumps(sc.exports_sync.mods(), indent=1))
s.detach()
