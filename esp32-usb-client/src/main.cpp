#include <Arduino.h>
#include <esp_rom_crc.h>
#include <cmath>

constexpr int W=192,H=108,D=88,Y=16;
static uint8_t *world[Y],*pixels,*packed;
static TaskHandle_t worker;
static SemaphoreHandle_t done;
static uint8_t body[4096];
struct __attribute__((packed)) Header {uint32_t magic,id,len,op;};
struct Camera {float x,y,z,yaw,pitch;int rank,size;};
static Camera c;
static float sx,cx,sy,cy;
static int rows;
static uint32_t crc(const void* p, size_t n,uint32_t seed=0){
  return esp_rom_crc32_le(seed,(const uint8_t*)p,n);
}

static inline bool inside(int x,int y,int z){return unsigned(x)<D && unsigned(z)<D && unsigned(y)<Y;}
// Coordinates are shifted by half a voxel on the wire to preserve integer block centers.
static inline uint8_t ray(float dx,float dy,float dz){
  int x=int(c.x),y=int(c.y),z=int(c.z);
  int i=dx>=0?1:-1,j=dy>=0?1:-1,k=dz>=0?1:-1;
  int a=int(8192.f/fmaxf(fabsf(dx),0.00002f)),b=int(8192.f/fmaxf(fabsf(dy),0.00002f)),d=int(8192.f/fmaxf(fabsf(dz),0.00002f));
  int u=(i>0?x+1-c.x:c.x-x)*a,v=(j>0?y+1-c.y:c.y-y)*b,w=(k>0?z+1-c.z:c.z-z)*d;
  for(int h=0;h<150;h++){
    int t,face;
    if(u<v && u<w){t=u;u+=a;x+=i;face=i>0?1:2;}
    else if(v<w){t=v;v+=b;y+=j;face=j<0?0:3;}
    else{t=w;w+=d;z+=k;face=k>0?2:1;}
    if(!inside(x,y,z)||t>64*8192)return 0;
    int material=world[y][z*D+x];
    if(material){
      int fog=std::min(3,t/(8192*12));
      int tone=((x*17+y*7+z*13)^(x>>1)^(z>>1))&1;
      return material*32+face*8+fog*2+tone;
    }
  }
  return 0;
}
static void render(int lane){
  for(int row=lane;row<rows;row+=2){
    float v=(53.5f-(row*c.size+c.rank))/111.f;
    float forward=cy-v*sy,dy=sy+v*cy;
    for(int col=0;col<W;col++){
      float u=(col-95.5f)/111.f;
      pixels[row*W+col]=ray(forward*sx+u*cx,dy,-forward*cx+u*sx);
    }
  }
}
static void task(void*){
  for(;;){ulTaskNotifyTake(pdTRUE,portMAX_DELAY);render(1);xSemaphoreGive(done);}
}
static void reply(uint32_t id,uint32_t code,const void* data,int n){
  Header h{0x32544f49,id,(uint32_t)n,code};
  uint32_t check=crc(data,n,crc(&h,sizeof h));
  Serial.write((uint8_t*)&h,sizeof h);
  for(int offset=0;offset<n;offset+=384){
    Serial.write(((const uint8_t*)data)+offset,std::min(384,n-offset));
    if(offset+384<n){Serial.flush();delay(1);}
  }
  Serial.write((uint8_t*)&check,4);
}
void setup(){
  pinMode(2,INPUT);
  Serial.setRxBufferSize(8192);Serial.begin(921600);Serial.setTimeout(500);

  pixels=(uint8_t*)malloc(W*H);
  packed=(uint8_t*)malloc(W*H+2);
  for(auto &p:world)p=(uint8_t*)calloc(D*D,1);
  done=xSemaphoreCreateBinary();
  xTaskCreatePinnedToCore(task,"alternate",4096,nullptr,1,&worker,0);
  Serial.printf("IOT2 ready %u\n",ESP.getFreeHeap());
}
void loop(){
  if(!Serial.available()){delay(1);return;}
  if(Serial.read()!=0x49)return;
  Header h{};h.magic=0x49;
  if(Serial.readBytes((uint8_t*)&h+1,15)!=15||h.magic!=0x32544f49||h.len>sizeof body)return;
  uint32_t check;
  if((h.len&&Serial.readBytes(body,h.len)!=h.len)||Serial.readBytes((uint8_t*)&check,4)!=4||check!=crc(body,h.len,crc(&h,sizeof h)))return;
  uint32_t fault=(!pixels||!packed||!done||!worker)?100:0;
  for(int y=0;y<Y;y++)if(!world[y])fault=y+1;
  if(fault){reply(h.id,255,&fault,4);return;}
  if(h.op==1){
    for(auto p:world)memset(p,0,D*D);
    uint32_t info[]={W,H,ESP.getFreeHeap(),getCpuFrequencyMhz()};
    reply(h.id,1,info,sizeof info);
  }else if(h.op==2&&h.len%7==0){
    for(unsigned s=0;s<h.len;s+=7){
      uint8_t* q=body+s;
      if(q[6]>7||!inside(q[0],q[1],q[2])||!inside(q[3],q[4],q[5]))return;
      for(int y=q[1];y<=q[4];y++)for(int z=q[2];z<=q[5];z++)
        for(int x=q[0];x<=q[3];x++)world[y][z*D+x]=q[6];
    }
    uint32_t digest=0;for(auto p:world)digest=crc(p,D*D,digest);
    reply(h.id,2,&digest,4);
  }else if(h.op==3&&h.len==sizeof c){
    memcpy(&c,body,sizeof c);
    if(c.size<1||c.size>3||c.rank<0||c.rank>=c.size||!inside(int(c.x),int(c.y),int(c.z)))return;
    uint32_t start=micros();
    rows=H/c.size;
    sx=sinf(c.yaw);cx=cosf(c.yaw);sy=sinf(c.pitch);cy=cosf(c.pitch);
    xTaskNotifyGive(worker);render(0);
    xSemaphoreTake(done,portMAX_DELAY);
    int n=rows*W,out=0;
    for(int a=0;a<n&&out<n;){
      int last=a+1;
      while(last<n&&last-a<255&&pixels[last]==pixels[a])last++;
      packed[out++]=last-a;packed[out++]=pixels[a];a=last;
    }
    uint32_t duration=micros()-start;
    reply(h.id,(duration<<1)|(out<n),out<n?packed:pixels,std::min(out,n));
  }
}
