#include <Arduino.h>
#include <esp_rom_crc.h>
#include <cmath>
#include <Preferences.h>
#include <cJSON.h>
#include "templates.h"

constexpr int W=192,H=108,D=88,Y=16,S=D+2;
static int highest;
static uint8_t *world[Y],*pixels,*packed;
struct Bounds {int left=D,right=-1,nearZ=D,farZ=-1;};
// Merge occupied horizontal runs over successive rows. If a layer is
// more complex than the fixed budget, a full-map bound is always safe.
constexpr int CAP=24;
struct Plane {float near,far,left,right;};
static Bounds boxes[Y][CAP];
static Plane views[Y][CAP];
static int count[Y];
static void indexLayer(int y){
  int &n=count[y];n=0;
  for(int z=0;z<D;z++){
    auto row=world[y]+(z+1)*S+1;
    for(int x=0;x<D;){
      if(!row[x]){++x;continue;}
      int lo=x;
      while(x<D&&row[x])++x;
      int k=0;
      for(;k<n;k++){
        auto &box=boxes[y][k];
        if(box.left==lo&&box.right==x-1&&box.farZ==z-1){box.farZ=z;break;}
      }
      if(k==n){
        if(n==CAP){boxes[y][0]={0,D-1,0,D-1};n=1;return;}
        boxes[y][n++]={lo,x-1,z,z};
      }
    }
  }
}
static uint32_t worldCrc;

static TaskHandle_t worker;
static SemaphoreHandle_t done;
static uint8_t body[4096];
struct __attribute__((packed)) Header {uint32_t magic,id,len,op;};
struct Camera {float x,y,z,yaw,pitch;int rank,size;};
static Camera c;
static float sx,cx,sy,cy;
// Expand both horizontal axes. At range 64 the Q13 crossing
// truncation is below .018 voxel per axis, including boundary ties.
static void project(){
  for(int y=0;y<=highest;y++)for(int k=0;k<count[y];k++){
    const auto& b=boxes[y][k];
    float x=b.left-c.x,z=b.nearZ-c.z,w=b.right+1-c.x,d=b.farZ+1-c.z;
    views[y][k]={
      fminf(x*sx,w*sx)-fmaxf(z*cx,d*cx)-.10f,
      fmaxf(x*sx,w*sx)-fminf(z*cx,d*cx)+.10f,
      fminf(x*cx,w*cx)+fminf(z*sx,d*sx)-.10f,
      fmaxf(x*cx,w*cx)+fmaxf(z*sx,d*sx)+.10f};
  }
}
static int rows;
static volatile int completed, released;
constexpr int BANDS=9;
static uint32_t crc(const void* p, size_t n,uint32_t seed=0){
  return esp_rom_crc32_le(seed,(const uint8_t*)p,n);
}

static inline bool inside(int x,int y,int z){return unsigned(x)<D && unsigned(z)<D && unsigned(y)<Y;}
// Coordinates are shifted by half a voxel on the wire to preserve integer block centers.
// One solid sentinel ring makes leaving the map a single byte test.
// DDA ties cross Z, then Y, then X, as in the original renderer.
static bool resident=false,woodland=false;
static inline uint8_t ray(float dx,float dy,float dz,int b,int v,int y,int skip){
  int x=int(c.x),z=int(c.z);
  int i=dx>=0?1:-1,j=dy>=0?1:-1,k=dz>=0?S:-S;
  int a=int(8192.f/fmaxf(fabsf(dx),0.00002f)),d=int(8192.f/fmaxf(fabsf(dz),0.00002f));
  int u=(i>0?x+1-c.x:c.x-x)*a,w=(k>0?z+1-c.z:c.z-z)*d;
  if(skip>0){
    // Only skip crossings strictly before the interval, preserving ties.
    int nx=u<skip ? (skip-1-u)/a+1 : 0;
    int nz=w<skip ? (skip-1-w)/d+1 : 0;
    x+=nx*i;z+=nz*(k>0?1:-1);
    if(unsigned(x)>=D||unsigned(z)>=D)return 0;
    u+=nx*a;w+=nz*d;
  }
  int offset=(z+1)*S+x+1;
  const uint8_t *layer=world[y];
  int filter=0,light=0;
  for(;;){
    int t,face;
    if(u<v && u<w){t=u;u+=a;offset+=i;face=i>0?1:2;}
    else if(v<w){t=v;v+=b;y+=j;if(unsigned(y)>unsigned(highest))return filter;layer=world[y];face=j<0?0:3;}
    else{t=w;w+=d;offset+=k;face=k>0?2:1;}
    int material=layer[offset];
    if(!material)continue;
    if(material==255||t>64*8192)return filter;
    if(resident){
      int m=material>>5;
      if(m==7||(!woodland&&m==5)){
        if(!filter){filter=m<<5;light=face;}
        continue;
      }
      if(filter)return filter+(m<<2)+((face+(material&1)+light)&3);
      if(material<32)return material==24?24+face:material;
    }
    int fog=std::min(3,t/(8192*12));
    return material+face*8+fog*2;
  }
}
static inline __attribute__((always_inline)) void render(int lane,int firstRow){
  for(int row=lane;row<rows;row+=2){
    float v=(53.5f-((row+firstRow)*c.size+c.rank))/111.f;
    float forward=cy-v*sy,dy=sy+v*cy;
    int y=int(c.y);
    const int step=dy>=0?1:-1;
    const int b=int(8192.f/fmaxf(fabsf(dy),0.00002f));
    int first=(step>0?y+1-c.y:c.y-y)*b;
    constexpr int TILE=8,N=W/TILE,LIMIT=64*8192;
    struct Start {int y,v,skip;};
    Start start[N];
    int entry=0;
    // Walk layers in crossing order. Each tile saves its first possible
    // occupied interval. It still renders all of its rays independently.
    uint32_t pending=(1u<<N)-1;
    while(pending && unsigned(y)<Y && entry<=LIMIT){
      float lo=entry*(forward/8192.f),hi=std::min(first,LIMIT)*(forward/8192.f);
      float low=fminf(lo,hi),high=fmaxf(lo,hi);
      float nearT=entry/8192.f,farT=std::min(first,LIMIT)/8192.f;
      uint32_t active=0;
      for(int k=0;k<count[y];k++){
        const auto& box=views[y][k];
        if(high<box.near||low>box.far)continue;
        // Conservative horizontal projection. A box crossing the camera
        // plane may cover the entire row.
        float minT=nearT,maxT=farT;
        if(forward>.05f){
          minT=fmaxf(minT,box.near/forward);
          maxT=fminf(maxT,box.far/forward);
        }
        int left=0,right=N-1;
        if(maxT>.00001f){
          if(box.left>0)left=std::min(N,std::max(0,int((94.f+111.f*box.left/maxT)/TILE)));
          else if(minT>.01f)left=std::max(0,int((94.f+111.f*box.left/minT)/TILE));
          if(box.right<0)right=std::max(-1,int((97.f+111.f*box.right/maxT)/TILE));
          else if(minT>.01f)right=std::min(N-1,int((97.f+111.f*box.right/minT)/TILE));
        }
        if(right<left)continue;
        uint32_t mask=(((1u<<(right+1))-1)^((1u<<left)-1))&pending;
        int skip=std::max(entry,int(minT*8192));
        while(mask){
          int bit=__builtin_ctz(mask);mask&=mask-1;
          auto& a=start[bit];
          if(!(active&(1u<<bit))||a.skip>skip){
            bool replay=skip==entry&&y!=int(c.y);
            a={replay?y-step:y,replay?entry:first,skip};
          }
          active|=1u<<bit;
        }
      }
      pending&=~active;
      entry=first;
      if(entry>LIMIT)break;
      first+=b;y+=step;
    }
    auto line=pixels+(((firstRow/rows)&1)*rows+row)*W;
    for(int t=0;t<N;t++){
      if(pending&(1u<<t)){memset(line+t*TILE,0,TILE);continue;}
      auto a=start[t];
      for(int col=t*TILE;col<(t+1)*TILE;col++){
        float u=(col-95.5f)/111.f;
        line[col]=ray(forward*sx+u*cx,dy,-forward*cx+u*sx,b,a.v,a.y,a.skip);
      }
    }
  }
}
#include "resident.h"
static void task(void*){
  for(;;){
    ulTaskNotifyTake(pdTRUE,portMAX_DELAY);
    for(int band=0;band<BANDS;band++){
      // Two alternating bands. Wait for the encoder to release the older one.
      while(__atomic_load_n(&released,__ATOMIC_ACQUIRE)+2<=band)taskYIELD();
      render(1,(BANDS-1-band)*rows);
      __atomic_store_n(&completed,band+1,__ATOMIC_RELEASE);
    }
    xSemaphoreGive(done);
  }
}
static void reply(uint32_t id,uint32_t code,const void* data,int n){
  Header h{0x32544f49,id,(uint32_t)n,code};
  uint32_t check=crc(data,n,crc(&h,sizeof h));
  Serial.write((uint8_t*)&h,sizeof h);
  Serial.write((const uint8_t*)data,n);
  Serial.write((uint8_t*)&check,4);
}
void setup(){
  pinMode(2,INPUT);
  Serial.setTxBufferSize(8192);Serial.setRxBufferSize(8192);Serial.begin(921600);Serial.setTimeout(500);

  pixels=(uint8_t*)malloc(2*W*H/BANDS);
  resident_game::overlay=(uint8_t*)malloc(W*H);
  resident_game::edits=(resident_game::Change*)malloc(resident_game::MAX_EDITS*sizeof(resident_game::Change));
  packed=(uint8_t*)malloc(W*H/BANDS+4);
  for(auto &p:world)p=(uint8_t*)malloc(S*S);
  done=xSemaphoreCreateBinary();
  xTaskCreatePinnedToCore(task,"alternate",4096,nullptr,1,&worker,0);
  Serial.printf("IOT2 ready %lu\n",ESP.getFreeHeap());
}
void loop(){
  uint8_t firstByte;
  if(Serial.readBytes(&firstByte,1)!=1||firstByte!=0x49)return;
  Header h{};h.magic=0x49;
  if(Serial.readBytes((uint8_t*)&h+1,15)!=15||h.magic!=0x32544f49||h.len>sizeof body)return;
  uint32_t check;
  if((h.len&&Serial.readBytes(body,h.len)!=h.len)||Serial.readBytes((uint8_t*)&check,4)!=4||check!=crc(body,h.len,crc(&h,sizeof h)))return;
  uint32_t fault=(!pixels||!packed||!done||!worker)?100:0;
  for(int y=0;y<Y;y++)if(!world[y])fault=y+1;
  if(fault){reply(h.id,255,&fault,4);return;}
  if(h.op>=5 && h.op<=8){residentRequest(h);return;}
  if(h.op==1){
    resident=false;
    highest=0;worldCrc=0;
    memset(count,0,sizeof count);
    for(auto p:world){
      memset(p,255,S*S);
      for(int z=1;z<=D;z++)memset(p+z*S+1,0,D);
    }
    uint32_t info[]={W,H,ESP.getFreeHeap(),getCpuFrequencyMhz()};
    reply(h.id,1,info,sizeof info);
  }else if(h.op==2&&h.len%7==0){
    for(unsigned s=0;s<h.len;s+=7){
      uint8_t* q=body+s;
      if(q[6]>7||!inside(q[0],q[1],q[2])||!inside(q[3],q[4],q[5]))return;
      if(q[6])highest=std::max(highest,int(q[4]));
      for(int y=q[1];y<=q[4];y++){
        for(int z=q[2];z<=q[5];z++)
        for(int x=q[0];x<=q[3];x++){
          int tone=(x ^ y ^ z ^ (x>>1) ^ (z>>1))&1;
          world[y][(z+1)*S+x+1]=q[6]?q[6]*32+tone:0;
        }
      }
    }
    if(h.len)for(int y=0;y<=highest;y++)indexLayer(y);
    if(h.len || !worldCrc){
      worldCrc=0;
      uint8_t material[D];
      for(auto p:world)for(int z=1;z<=D;z++){
        for(int x=0;x<D;x++)material[x]=p[z*S+1+x]>>5;
        worldCrc=crc(material,D,worldCrc);
      }
    }
    reply(h.id,2,&worldCrc,4);
  }else if(h.op==3&&(h.len==sizeof c||(resident&&h.len==8))){
    if(h.len==8){
      if(!resident)return;
      c=playerCam();
      memcpy(&c.rank,body,8);
    }else{
      resident=false;
      memcpy(&c,body,sizeof c);
    }
    if(c.size<1||c.size>3||c.rank<0||c.rank>=c.size||!inside(int(c.x),int(c.y),int(c.z)))return;
    uint32_t start=micros();
    rows=H/(c.size*BANDS);
    sx=sinf(c.yaw);cx=cosf(c.yaw);sy=sinf(c.pitch);cy=cosf(c.pitch);project();
    // Stream while the UART drains the preceding band. One CRC covers
    // the header, all nine length-prefixed bands, and the worker timer.
    Header outHead{0x32544f49,h.id,0,0x36545342};
    uint32_t running=crc(&outHead,sizeof outHead);
    Serial.write((uint8_t*)&outHead,sizeof outHead);
    __atomic_store_n(&released,0,__ATOMIC_RELEASE);
    __atomic_store_n(&completed,0,__ATOMIC_RELEASE);
    xTaskNotifyGive(worker);
    for(int band=0;band<BANDS;band++){
      render(0,(BANDS-1-band)*rows);
      while(__atomic_load_n(&completed,__ATOMIC_ACQUIRE)<=band)taskYIELD();
      auto block=pixels+((BANDS-1-band)&1)*rows*W;
      if(resident)compose(block,(BANDS-1-band)*rows);
      // Foreground first. One token may encode two short tone changes.
      int n=rows*W,out=0,prior=0;
      for(int a=0;a<n&&out<n;){
        int last=a+1;
        while(last<n&&block[last]==block[a])last++;
        int length=last-a;
        if(a && (block[a]^block[a-1])==1 && length<=48){
          if(prior && length<=12){
            packed[out-1]=112+12*(prior-1)+length-1;
            prior=0;
          }else{
            packed[out++]=63+length;
            prior=length<=12?length:0;
          }
        }else{
          prior=0;
          if(length>63){
            packed[out++]=0;packed[out++]=length;packed[out++]=length>>8;
          }else packed[out++]=length;
          packed[out++]=block[a];
        }
        a=last;
      }
      uint16_t len=std::min(out,n);
      uint8_t *data=out<n?packed:block;
      running=crc(data,len,crc(&len,2,running));
      Serial.write((uint8_t*)&len,2);
      Serial.write(data,len);
      __atomic_store_n(&released,band+1,__ATOMIC_RELEASE);
    }
    xSemaphoreTake(done,portMAX_DELAY);
    uint32_t duration=micros()-start;
    running=crc(&duration,4,running);
    Serial.write((uint8_t*)&duration,4);
    Serial.write((uint8_t*)&running,4);
    Serial.flush();delayMicroseconds(280);
  }
}
