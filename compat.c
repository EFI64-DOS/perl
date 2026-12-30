// SPDX-License-Identifier: MIT
#include <os_api.h>
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>
#include <grp.h>
#include <fcntl.h>
#include <time.h>
#include <utime.h>
#include <sys/stat.h>
#include <stdarg.h>
#include <string.h>
#include <dirent.h>

static mode_t mask = 022;
mode_t umask(mode_t n) {
    mode_t old = mask;
    mask = n & 0777;
    return old;
}
int perl_open(const char *path, int flags, ...) {
    if (!(flags & O_CREAT)) return open(path, flags);
    va_list ap;
    va_start(ap, flags);
    int mode = va_arg(ap, int);
    va_end(ap);
    return open(path, flags, mode & ~mask);
}
int perl_mkdir(const char *path, mode_t mode) { return mkdir(path, mode & ~mask); }
int truncate(const char *path, off_t size) {
    int fd = open(path,O_WRONLY);
    if (fd < 0) return -1;
    int rc = ftruncate(fd,size), saved=errno;
    close(fd);
    errno=saved;
    return rc;
}
int utime(const char *path, const struct utimbuf *t) {
    int fd=open(path,O_RDONLY);
    if (fd<0) return -1;
    int rc=efi64dos_syscall(SYS_FMTIME,fd,t?t->modtime:time(NULL),0);
    int saved=rc<0 ? efi64dos_syscall(SYS_ERROR,0,0,0) : errno;
    close(fd);
    errno=saved;
    return rc;
}
static struct group *lookup_group(const char *name, gid_t gid) {
    static char line[4096], *members[256];
    static struct group gr;
    FILE *fp=fopen("/etc/group","r");
    if(!fp) return NULL;
    while(fgets(line,sizeof line,fp)) {
        line[strcspn(line,"\r\n")]=0;
        char *p=line;
        gr.gr_name=strsep(&p,":");
        gr.gr_passwd=strsep(&p,":");
        char *id=strsep(&p,":");
        if (!p || !*id) continue;
        gr.gr_gid=strtoul(id,NULL,10);
        if (name ? strcmp(gr.gr_name,name) : gid!=gr.gr_gid) continue;
        size_t n=0;
        while(p && *p && n<255) members[n++]=strsep(&p,",");
        members[n]=NULL;
        gr.gr_mem=members;
        fclose(fp);
        return &gr;
    }
    fclose(fp);
    return NULL;
}
struct group *getgrgid(gid_t id) { return lookup_group(NULL,id); }
struct group *getgrnam(const char *name) { return lookup_group(name,0); }

#include <locale.h>
// Perl resets ignored categories to C by passing a composite LC_ALL string.
// EDOS has a single locale. Validate every requested category with libc.
char *perl_setlocale(int category, const char *name) {
    if (category != LC_ALL || !name || strncmp(name,"LC_",3))
        return setlocale(category,name);
    char *copy=strdup(name);
    if (!copy) return NULL;
    char *rest=copy, *item;
    while ((item=strsep(&rest,";"))) {
        char *val=strchr(item,'=');
        if (!val || !setlocale(LC_ALL,val+1)) {
            free(copy);
            return NULL;
        }
    }
    free(copy);
    return setlocale(LC_ALL,NULL);
}
