"""Publish a verified S17 review bundle without the Blender file browser's last directory.

Uses an explicitly supplied libzstd and changes only matching directory fields in
this export format. Validate the decompressed scene, the two levels of checksums,
and the original STL/3MF payloads. Never write to the source tree.
"""
import ctypes as C
import hashlib
import io
import json
from pathlib import Path
import re
import sys
import zipfile
import portable

def sha(data):
    return hashlib.sha256(data).hexdigest()

def require(ok, error):
    if not ok:
        raise ValueError(error)

class Frames:
    def __init__(self, library):
        self.lib = C.CDLL(str(Path(library).resolve(strict=True)))
        ptr, size = C.c_void_p, C.c_size_t
        for name, args in {
            'getFrameContentSize': [ptr, size],
            'findFrameCompressedSize': [ptr, size],
            'decompress': [ptr, size, ptr, size],
            'compress': [ptr, size, ptr, size, C.c_int],
            'compressBound': [size]
        }.items():
            func = getattr(self.lib, 'ZSTD_' + name)
            func.argtypes = args
            func.restype = size
            setattr(self, name, func)

    def split(self, data):
        offset = 0
        while offset < len(data):
            remaining = data[offset:]
            n = self.findFrameCompressedSize(remaining, len(remaining))
            require(0 < n <= len(remaining), 'Invalid zstd frame')
            size = self.getFrameContentSize(remaining, n)
            require(size < 2**28, 'Unexpected frame size')
            buf = C.create_string_buffer(size)
            require(self.decompress(buf, size, remaining, n) == size, 'zstd decode')
            yield remaining[:n], buf.raw
            offset += n

    def pack(self, raw):
        limit = self.compressBound(len(raw))
        buf = C.create_string_buffer(limit)
        n = self.compress(buf, limit, raw, len(raw), 3)
        require(0 < n <= limit, 'zstd encode')
        return buf.raw[:n]

    def scene(self, data):
        directory = re.compile(br'(?i)[a-z]:[\\/]users[\\/][^\0\r\n]{1,400}(?=\0)')
        parts, expected = [], hashlib.sha256()
        changed = 0
        for packed, raw in self.split(data):
            copy, count = directory.subn(lambda m: b'//'.ljust(len(m[0]), b'\0'), raw)
            changed += count
            expected.update(copy)
            parts.append(self.pack(copy) if count else packed)
        require(changed <= 1, 'Inspect additional paths before publication')
        output = b''.join(parts)
        check = hashlib.sha256()
        for _, block in self.split(output):
            require(not directory.search(block), 'Unresolved user path')
            check.update(block)
        require(check.digest() == expected.digest(), 'Unexpected scene change')
        return output

def rewrite(source, destination, replacements):
    """Replace only named members and recalculate the complete checksum file."""
    hashes = {}
    with zipfile.ZipFile(source) as z, zipfile.ZipFile(destination, 'w') as out:
        original = {n:h for h,n in (row.split('  ', 1) for row in
                    z.read('SHA256SUMS.txt').decode().splitlines())}
        require(set(replacements) <= set(original), 'Unknown ZIP member')
        for item in z.infolist():
            name = item.filename
            if name == 'SHA256SUMS.txt':
                continue
            before = z.read(name)
            require(sha(before) == original[name], 'Source hash mismatch ' + name)
            data = replacements.get(name, before)
            if isinstance(data, Path):
                data = data.read_bytes()
            hashes[name] = sha(data)
            if name.endswith(('.stl', '.3mf', '.glb')):
                require(hashes[name] == original[name], 'Changed geometry ' + name)
            out.writestr(item, data, compresslevel=2)
        out.writestr(z.getinfo('SHA256SUMS.txt'),
                     ''.join(h+'  '+k+'\n' for k,h in sorted(hashes.items())).encode())

def main(source, target, library):
    require(not target.exists(), 'Choose an empty output location')
    frames = Frames(library)
    portable.verify(source)
    target.mkdir(parents=True)
    result = target/source.name
    scenes, updates, trace = {}, {}, dict(scenes={}, kits={})
    with zipfile.ZipFile(source) as z:
        data_key = 'drawing/17/data.js'
        page = z.read(data_key)
        content = json.loads(page.split(b'=', 1)[1].strip().rstrip(b';'))
        roles = [*content['roles'],content['crest']]
        for role in roles:
            code = role['id']
            files = role['files']
            folder = target/code
            folder.mkdir()
            for key in ('blend', 'alt'):
                if not files.get(key):
                    continue
                name = files[key].removeprefix('../../')
                before = z.read(name)
                output = frames.scene(before)
                path = folder/(key+'.blend')
                path.write_bytes(output)
                updates[name] = path
                scenes[name] = (sha(before),sha(output))
                trace['scenes'][name] = dict(source=sha(before), public=sha(output))
            package = files['kit'].removeprefix('../../')
            kit = target/Path(package).name
            original = io.BytesIO(z.read(package))
            require(sha(original.getbuffer()) == files['sha'], 'Kit origin mismatch')
            scene = files['blend'].removeprefix('../../')
            old, new = scenes[scene]
            with zipfile.ZipFile(original) as src:
                require(sha(src.read('assembly.blend')) == old, 'Wrong kit scene')
                check = src.read('review/scene-check.json')
                require(json.loads(check)['assembly_sha256'] == old, 'Scene record mismatch')
                changes = {'assembly.blend': updates[scene],
                           'review/scene-check.json': check.replace(old.encode(),new.encode())}
                control = 'review/controlled-replay.json'
                if control in src.namelist():
                    base = trace['kits']['ember-fold']
                    copy = src.read(control).replace(base['source'].encode(),base['public'].encode())
                    require(json.loads(copy)['reference_zip'] == base['public'], 'Wrong baseline')
                    changes[control] = copy
                    updates['drawing/17/'+files['replay']] = copy
            rewrite(original, kit, changes)
            with zipfile.ZipFile(kit) as rebuilt:
                for row in rebuilt.read('SHA256SUMS.txt').decode().splitlines():
                    h, name = row.split('  ', 1)
                    require(sha(rebuilt.read(name)) == h, 'Kit check failed ' + name)
            updates[package] = kit
            key = package.rsplit('/',1)[0]+'/result.json'
            summary = json.loads(z.read(key))
            fresh = sha(kit.read_bytes())
            summary['package'].update(bytes=kit.stat().st_size,sha256=fresh)
            updates[key] = json.dumps(summary,ensure_ascii=False,indent=2).encode()+b'\n'
            page = page.replace(files['sha'].encode(),fresh.encode())
            trace['kits'][code] = dict(source=files['sha'], public=fresh)
            print('Verified',code,fresh,flush=True)
        updates[data_key] = page
    rewrite(source, result, updates)
    count = portable.verify(result)
    with result.open('rb') as f:
        trace['workbench'] = portable.sha256(f)
    (target/'publication.json').write_text(json.dumps(trace,indent=2)+'\n',encoding='utf8',newline='\n')
    print(count,trace['workbench'])

if __name__=='__main__':
    main(*map(Path,sys.argv[1:]))
