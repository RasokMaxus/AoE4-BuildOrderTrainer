import struct, sys, os
def listing(path):
    f=open(path,'rb'); h=f.read(400)
    hbo,hbl,dbo,dbl=struct.unpack_from('<QIQQ',h,140)
    f.seek(hbo); hb=f.read(hbl)
    toc=struct.unpack_from('<12I',hb,0)
    fo,fc,fio,fic,so,sl=toc[2:8]
    def s(off):
        e=hb.index(b'\0',so+off); return hb[so+off:e].decode('utf8','replace')
    folders=[struct.unpack_from('<5I',hb,fo+i*20) for i in range(fc)]
    files=[struct.unpack_from('<IIQIIBBI',hb,fio+i*30) for i in range(fic)]
    for name_off,fs,fe,fis,fie in folders:
        d=s(name_off)
        for i in range(fis,fie):
            print(os.path.join(d,s(files[i][0])).replace(chr(92),'/'))
listing(sys.argv[1])
