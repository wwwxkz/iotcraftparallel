#include <stdint.h>
#include <string.h>
#include "tree.h"
// Decode a complete rank directly into reverse band order.
__declspec(dllexport) int unpack(const unsigned char *buf,int length,unsigned char *dst,int bands,int size){
    if(size<1||size>6912||bands<1||bands>18)return -1;
    unsigned char tmp[6912];
    int at=0;
    for(int k=bands-1;k>=0;k--){
        if(at+2>length)return -2;
        int n=buf[at]+256*(buf[at+1]&127),h=buf[at+1]&128;
        at+=2;
        if(!n||at+n>length||n>size)return -3;
        const unsigned char *p=buf+at;at+=n;
        unsigned char *o=dst+k*size;
        if(!h&&n==size){memcpy(o,p,n);continue;}
        if(h){
            int node=0,out=0,ended=0;
            for(int j=0;j<8*n;j++){
                node=tree[node][(p[j/8]>>(7-j%8))&1];
                if(node<0){
                    if(node==-257){ended=1;break;}
                    if(out==size)return -4;
                    tmp[out++]=-node-1;node=0;
                }
            }
            if(!ended)return -5;
            n=out;p=tmp;
        }
        int pos=0,c=0;
        for(int i=0;i<n;){
            int v=p[i++];
            if(v>=112){
                int first=(v-112)/12+1;
                v=(v-112)%12+1;
                if(pos+first+v>size)return -6;
                memset(o+pos,c^1,first);pos+=first;
            }else if(v>=64){c^=1;v-=63;}
            else{
                if(!v){if(i+2>=n)return -7;v=p[i]+256*p[i+1];i+=2;}
                if(i==n||!v)return -8;
                c=p[i++];
            }
            if(pos+v>size)return -9;
            memset(o+pos,c,v);pos+=v;
        }
        if(pos!=size)return -10;
    }
    return at==length?0:-11;
}
