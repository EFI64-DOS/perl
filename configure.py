#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Generate target Perl configuration without executing guest probes on macOS."""
from pathlib import Path
import re, subprocess as sp, os, sys

root = Path(__file__).resolve().parent
src = root / 'upstream'
out = Path(sys.argv[1]).resolve()
out.mkdir(parents=True, exist_ok=True)
os.chdir(out)
# Use Perl's shipped LLP64 template for scalar widths, never the host Config.
cfg = dict(re.findall("^([A-Za-z_0-9]+)='(.*)'$", (src/'win32/config.gc').read_text(), re.M))
for k,v in cfg.items():
    if '~' in v or '\\' in v or 'Win32' in v: cfg[k]=''
    if k.startswith(('d_', 'i_')): cfg[k]='undef'
for k in """PRIXU64 PRId64 PRIi64 PRIo64 PRIu64 PRIx64 access archlib casti32 castneg
perl_lc_all_uses_name_value_pairs sigaction sigprocmask sysconf setlocale closedir copysign dbl_dig difftime double_has_inf double_has_nan double_has_negative_zero
double_has_subnormals double_style_ieee dup2 fd_set fcntl flexfnam fork ftruncate getcwd
gettimeod gmtime_r isascii isfinite isinf isnan isnormal link localtime_r longlong lseekproto
lstat mkdir mktime non_int_bitfields nv_zero_is_allbits_zero pipe poll ptrdiff_t quad readdir
readlink rename rewinddir rmdir select signbit snprintf stat static_inline strftime strtod
strtol strtoll strtoul strtoull umask system time u32align uname voidsig vsnprintf waitpid
wcscmp memmove memcpy memset memchr strerror strchr strdup strnlen unistd getppid
fstat fchmod truncate chmod getpid isatty fsync fseeko ftello mkstemp""".split():
    if 'd_'+k in cfg: cfg['d_'+k]='define'
for k in """dirent pwd grp utime fcntl stdbool stdint stdlib sysstat systypes time unistd syswait
systime sysselect syspoll poll string limits sysioctl sysutsname math locale""".split():
    if 'i_'+k in cfg: cfg['i_'+k]='define'
from extensions import extensions, generate
cfg["static_ext"]=cfg["extensions"]=" ".join(name.replace("::","/") for name,_,_ in extensions)
ver = re.findall(r'^#define PERL_(REVISION|VERSION|SUBVERSION)\s+(\d+)', (src/'patchlevel.h').read_text(), re.M)
for key,n in ver:
    cfg['PERL_'+key]=cfg[key.lower()]=cfg['api_'+key.lower()]=n
cfg['version']=cfg['api_versionstring']='.'.join(n for key,n in ver)
cfg.update(osname='efi64dos', osvers=(root.parent/'system/VERSION').read_text().strip(),
           archname='x86_64-efi64dos', myuname='efi64dos x86_64', package='perl5',
           prefix='/usr', prefixexp='/usr', installprefix='/usr', installprefixexp='/usr',
           sh='/bin/sh.exe', startsh='#!/bin/sh.exe', perlpath='/usr/bin/perl.exe',
           startperl='#!/usr/bin/perl.exe', cc='tcc', ccname='tcc', ld='tcc', ar='ar',
           make='make', full_sed='/bin/sed.exe', path_sep=':', cppflags="", so="dynll", dlext="dynll", targetsh="/bin/sh.exe", dlsrc="dl_none.xs", ccflags='', ldflags='', libs='',
           libperl='libperl.a', libc='libefi64dos_musl.a', useshrplib='false',
           usedl='undef', use64bitint='define', use64bitall='undef', uselargefiles='define',
           useperlio='define', usemallocwrap='define', byteorder='12345678',
           ivsize='8', uvsize='8', ptrsize='8', sizesize='8', ssize_t='ssize_t',
           ssizetype='ssize_t', ivtype='long long', uvtype='unsigned long long',
           ivdformat='"lld"', uvXUformat='"llX"', uvuformat='"llu"', uvoformat='"llo"', uvxformat='"llx"',
           nv_preserves_uv_bits='53', nv_overflows_integers_at='18446744073709551616.0',
           longdblsize='8', longdblkind='3', longdblmantbits='52', selecttype="fd_set *", direntrytype='struct dirent',
           lseektype='off_t', st_ino_size='8', st_dev_size='8', uidformat='"u"', gidformat='"u"',
           PERL_CONFIG_SH='true', config_args='EFI64-DOS cross build', src='.', cf_by='EFI64-DOS',
           privlib='/usr/lib/perl5', archlib='/usr/lib/perl5', bin='/usr/bin', scriptdir='/usr/bin',
           sitelib='/usr/local/lib/perl5', sitearch='/usr/local/lib/perl5', d_sitelib='define',
           d_sitearch='define', libpth='/usr/lib64 /usr/lib', incpath='/usr/include')
for k in ('privlib','archlib','bin','scriptdir','sitelib','sitearch'):
    cfg[k+'exp']=cfg['install'+k]=cfg[k]
signals='ZERO HUP INT QUIT ILL TRAP ABRT BUS FPE KILL USR1 SEGV USR2 PIPE ALRM TERM STKFLT CHLD CONT STOP TSTP TTIN TTOU URG XCPU XFSZ VTALRM PROF WINCH IO PWR SYS'.split()
numbers=list(map(str,range(len(signals))))
cfg.update(sig_name=' '.join(signals), sig_num=' '.join(numbers), sig_size=str(len(signals)),
           sig_count=str(len(signals)), sig_name_init=', '.join('"'+s+'"' for s in signals)+', 0',
           sig_num_init=', '.join(numbers)+', 0')
Path('config.sh').write_text(''.join(f"{k}='{v}'\n" for k,v in sorted(cfg.items())))
sp.run(['sh'],stdin=(src/'config_h.SH').open(),check=True,env={**os.environ,'CONFIG_SH':'./config.sh'})
sp.run(['/usr/bin/cc',src/'generate_uudmap.c','-o','genmap'],check=True)
sp.run(['./genmap','uudmap.h','bitcount.h','mg_data.h'],check=True)
Path('git_version.h').write_text('#define PERL_PATCHNUM "e122cbea1a01"\n#define PERL_GIT_UNPUSHED_COMMITS\n')
# Use musl's stream implementation with EDOS descriptor operations.
stdio = root.parent/'musl-libc/upstream/src/stdio/freopen.c'
body = stdio.read_text().replace('__syscall(SYS_fcntl,', 'fcntl(').replace('syscall(SYS_fcntl,', 'fcntl(')
body = body.replace('__dup3(f2->fd, f->fd, fl&O_CLOEXEC)', 'dup2(f2->fd, f->fd)')
Path('reopen.c').write_text(body)
posix = (root.parent/'gnu/gnulib/src/posix.c').read_text()
Path('posix.c').write_text(posix+'\nvoid rewinddir(DIR *d) { d->pos=0; }\n')
generate(src)
