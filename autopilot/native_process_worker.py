"""Private trusted Linux child launcher; limits before exec, not a sandbox."""
import os
import resource
import sys

def main():
    if len(sys.argv)!=2 or not sys.platform.startswith("linux"):
        return 3
    # Fixed resource ceilings. Direct exec preserves the PID used by timeout.
    resource.setrlimit(resource.RLIMIT_AS,(256*1024*1024,)*2)
    resource.setrlimit(resource.RLIMIT_FSIZE,(1024*1024,)*2)
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    resource.setrlimit(resource.RLIMIT_CPU,(30,30))
    path=sys.argv[1]
    os.execve(path,[path,"--memoized"],{"LANG":"C","LC_ALL":"C","PATH":"/usr/bin:/bin"})
    return 3

if __name__=="__main__":
    raise SystemExit(main())
