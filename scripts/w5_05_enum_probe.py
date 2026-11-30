"""Read-only enum registration instrumentation for the pinned FM27 editor build."""
import fm27_config as cfg

# L3: editor.exe 0x1405F6E00 traverses 16-byte {code, variant*} records.
# 0x140003440 sets a record property using the same layout; 0x1405DB130
# and 0x1405DAF40 each store a pointer to a three-pointer vector at variant+8.
# The enum vector has 8-byte variant pointers (0x14000E2A0).
JS = r"""
const wTarget = new Set(opt.enum_codes);
let wTypeBase = null;
function wPairs(v, stride) {
  const head = v.readPointer(), end = v.add(8).readPointer(), cap = v.add(16).readPointer();
  if (end.compare(head) < 0 || cap.compare(end) < 0 || (head.isNull() && !cap.isNull()))
    throw new Error('invalid vector bounds: ' + head + '/' + end + '/' + cap);
  const bytes = end.sub(head);
  if (bytes.compare(ptr(4096 * stride)) > 0 || bytes.toUInt32() % stride)
    throw new Error('vector length unsupported: ' + bytes);
  return Array.from({length:bytes.toUInt32() / stride}, (_, i) => head.add(i * stride));
}
function wProperties(v) {
  return new Map(wPairs(v, 16).map(p => [p.readU32(), p.add(8).readPointer()]));
}
function wScalar(v) {
  if (v === undefined || v.isNull()) return {type:'missing', value:null};
  const type = v.readPointer().sub(wTypeBase).toInt32();
  if (type === 0x28 || type === 0x38) return {type:'int32', value:v.add(8).readS32()};
  if (type === 0x88) {
    const p = v.add(8).readPointer();
    if (p.isNull()) return {type:'si_utf8', value:''};
    const n = p.readU32();
    if (n > 4096) throw new Error('string length unsupported: ' + n);
    return {type:'si_utf8', value:n ? p.add(4).readUtf8String(n) : ''};
  }
  return {type:'unknown', descriptor_offset:type, value:null};
}
// 0x140001EC4 loads this descriptor base from the RIP-relative global 0x1420CB0E0.
// Calculate rather than duplicating the RIP displacement in a second constant.
const wTypeGlobal = va(0x1ecb).add(va(0x1ec7).readS32());
function wDecode(v) {
  wTypeBase = wTypeGlobal.readPointer();
  if (wTypeBase.isNull() || !v.readPointer().equals(wTypeBase.add(0xb8)))
    throw new Error('expected record variant at ' + v);
  const pv = wProperties(v.add(8).readPointer()).get(1701738092); // envl
  if (pv === undefined || pv.isNull() || !pv.readPointer().equals(wTypeBase.add(0xa8)))
    throw new Error('expected envl list variant');
  return wPairs(pv.add(8).readPointer(), 8).map((p, ordinal) => {
    const row = p.readPointer();
    if (!row.readPointer().equals(wTypeBase.add(0xb8))) throw new Error('non-record entry ' + ordinal);
    const props = wProperties(row.add(8).readPointer());
    return {ordinal, enum_key:wScalar(props.get(1701737837)), enum_id:wScalar(props.get(1701734756)),
      label:wScalar(props.get(1851878757)), property_codes:Array.from(props.keys())};
  });
}
Interceptor.attach(va(0x5f6e00), {
  onEnter(args) {
    const code = args[1].toUInt32();
    if (!wTarget.has(code)) return;
    this.hit = {code, caller_va:String(this.returnAddress), source:String(args[2]), registry:String(args[0])};
    this.registry = args[0];
    this.variant = args[2];
    try { this.hit.entries = wDecode(this.variant); }
    catch(e) { this.hit.decode_error = String(e); }
  },
  onLeave() {
    if (this.hit === undefined) return;
    try {
      const destination = wProperties(this.registry).get(this.hit.code);
      if (destination !== undefined && !destination.isNull()) {
        this.hit.dest = String(destination);
        const result = wDecode(destination);
        this.hit.registry_readback_matches = this.hit.entries !== undefined &&
          JSON.stringify(result) === JSON.stringify(this.hit.entries);
      } else this.hit.registry_readback_matches = false;
    } catch(e) { this.hit.registry_error = String(e); }
    emit('enum_registration', this.hit);
  }
});
"""
