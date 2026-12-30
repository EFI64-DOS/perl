# SPDX-License-Identifier: MIT
from pathlib import Path
import subprocess as sp
import re, shutil

# Module, XS source and the file declaring its version, relative to the XS tree.
extensions = [
    ('POSIX','ext/POSIX/POSIX','lib/POSIX.pm'),
    ('Fcntl','ext/Fcntl/Fcntl','Fcntl.pm'),
    ('Cwd','dist/PathTools/Cwd','Cwd.pm'),
    ('IO','dist/IO/IO','IO.pm'),
    ('Data::Dumper','dist/Data-Dumper/Dumper','Dumper.pm'),
    ('List::Util','cpan/Scalar-List-Utils/ListUtil','lib/List/Util.pm'),
    ('File::Glob','ext/File-Glob/Glob','Glob.pm'),
    ('MIME::Base64','cpan/MIME-Base64/Base64','lib/MIME/Base64.pm'),
    ('Digest::MD5','cpan/Digest-MD5/MD5','MD5.pm'),
    ('Sys::Hostname','ext/Sys-Hostname/Hostname','Hostname.pm'),
    ('mro','ext/mro/mro','mro.pm'),
    ('attributes','ext/attributes/attributes','attributes.pm'),
    ('Hash::Util','ext/Hash-Util/Util','lib/Hash/Util.pm'),
    ('Storable','dist/Storable/Storable','lib/Storable.pm'),
    ('B','ext/B/B','B.pm'),
]

def generate(src):
    sp.run(['perl','-MDevel::PPPort','-e','Devel::PPPort::WriteFile() or die'],check=True)
    decl,init,files=[],[],[]
    for name,base,pm in extensions:
        xs=src/(base+'.xs')
        mod=name.replace('::','__')
        work=Path("ext",mod).resolve()
        shutil.copytree(xs.parent,work,dirs_exist_ok=True)
        if name=="B":
            for header in src.glob("*.h"):
                shutil.copyfile(header,header.name)
        if "const-xs.inc" in xs.read_text():
            sp.run(["perl","Makefile.PL","PERL_CORE=1"],cwd=work,check=True)
        version=re.search(r"""\$(?:B::)?VERSION\s*=\s*['"]?([0-9._]+)""", (xs.parent/pm).read_text()).group(1) if name!='attributes' else '0.37'
        out=Path('xs_'+mod+'.c').resolve()
        if name=="Fcntl":
            # musl aliases these even when the target omits their definitions.
            code=xs.read_text().replace('#include "const-c.inc"','#ifndef O_ASYNC\n#undef FASYNC\n#endif\n#ifndef O_NDELAY\n#define O_NDELAY O_NONBLOCK\n#endif\n#include "const-c.inc"')
            (work/xs.name).write_text(code)
        sp.run(['perl','-MExtUtils::ParseXS','-e',
                'ExtUtils::ParseXS::process_file(filename=>$ARGV[0],output=>$ARGV[1],prototypes=>0)',
                xs.name,out],cwd=work,check=True)
        if name=='POSIX':
            # Use the upstream "not implemented on this architecture" exception
            # for libc operations the EFI64-DOS ABI cannot provide.
            c=out.read_text().replace('(mknod((path), (mode) | S_IFIFO, 0))','not_here("mkfifo")')
            for call in ('pause()', 'tzset()', 'sigsuspend(sigset)', 'sigpending(sigset)'):
                c=c.replace(' '+call+';', ' not_here("'+call.split('(')[0]+'");')
            out.write_text(c.replace('ix ? sigsuspend(sigset) :', 'ix ? not_here("sigsuspend") :'))
        files.append(f'list(APPEND xs "{out}")')
        files.append(f'set_source_files_properties("{out}" PROPERTIES COMPILE_DEFINITIONS "XS_VERSION=\\"{version}\\";VERSION=\\"{version}\\"" COMPILE_OPTIONS "-UPERL_CORE;-DPERL_EXT=;-iquote;{work}")')
        decl.append(f'EXTERN_C void boot_{mod}(pTHX_ CV *);')
        init.append(f'    newXS("{name}::bootstrap", boot_{mod}, __FILE__);')
    Path('extensions.cmake').write_text('\n'.join(files)+'\n')
    body=(src/'miniperlmain.c').read_text().replace('static void xs_init (pTHX);','\n'.join(decl)+'\nstatic void xs_init (pTHX);')
    Path('perlmain.c').write_text(body.replace('    PERL_UNUSED_CONTEXT;', '\n'.join(init)))
