// ESP32-resident simulation. No world uploads, camera updates or HUD geometry
// arrive from the terminal. Input, network bytes and rank-zero time are replayed.
#include <cstdint>
#include <algorithm>
#include <esp_system.h>
#include <nvs_flash.h>
// Reject incompatible storage without invoking Arduino's automatic format.
extern "C" esp_err_t __real_nvs_flash_init();
extern "C" esp_err_t __wrap_nvs_flash_init(){
  auto e=__real_nvs_flash_init();
  return e==ESP_ERR_NVS_NO_FREE_PAGES||e==ESP_ERR_NVS_NEW_VERSION_FOUND?ESP_FAIL:e;
}
static void reply(uint32_t,uint32_t,const void*,int);
namespace resident_game {
struct Cell {int x,y,z;};
struct Change {Cell pos; uint8_t m; uint8_t pad[3];};
struct Stack {uint8_t item,n,uses;};
struct Save {
  uint32_t seed;
  int scene,creative,flight,slot,health,harvest;
  float food,hunger,heal,clock,vy;
  Cell origin;
  Camera pos;
  Stack slots[36];
  int edits;
};
struct __attribute__((packed)) Input {
  uint32_t tick;
  uint16_t elapsed,held;
  uint32_t press;
  int16_t dx,dy;
  int8_t wheel;
  uint8_t mx,my,network;
};
struct __attribute__((packed)) Setup {
  uint32_t seed;
  uint8_t scene,creative,boards,quick,rank;
  char room[32],name[24];
};
struct __attribute__((packed)) Ack {
  uint16_t elapsed;
  uint8_t boards,screen;
  uint32_t seed,digest,palette;
  uint32_t tick;
};
enum Page {MENU,PLAY,BAG,PAUSE,DEAD,FILES,CONSOLE};
enum Key {ENTER,ESC,SPACE,FLY,BACKPACK,EAT,HUD,MAP,HELP,SAVE,LOAD,WORKERS,
          LEFT,RIGHT,CLICK,USE,REROLL,DEBUG,DISCARD,BROWSE,INTERACT,MOVE_DEVICE,FOCUS,NUMBER};
constexpr int MAX_EDITS=512;
static Change *edits;
static Save g;
static Setup cfg;
static Input in;
static Page page;
static int pick=-1,noticeMs,workers,uiLevel=-1,sceneChoice,saveSlot;
static int mapMode;
static bool creativeChoice,showHud,showHelp,debugView,grounded,dirty;
static char notice[48];
static uint32_t clockMs,lastJump,worldHash;
static uint8_t *overlay,palette[256][3];
static float progress;
static Cell digging;
static int digSlot;
static const char* scenes[]={"WILDLANDS","MEDIEVAL","MODERN","DEFAULT","CREATIVE",
  "ROOM","HOUSE","NEW WORLD","BACKGROUND","TEST MAP","DEVICES"};
constexpr int SCENES=sizeof(scenes)/sizeof(*scenes);
// 6 low bits per horizontal coordinate select a cell. Pack quadrant tag and
// top Y+1 into one byte. Zero means unknown. Actor markers are not terrain.
static uint8_t surface[64][64];
static uint32_t probes,misses;
static void loadFixtures();
static const char* items[]={"HAND","GRASS","DIRT","STONE","LOG","LEAVES","PLANKS","WATER",
  "BENCH","STICK","BERRY","MEAL","PICK","AXE","SPADE","WOOD PICK","WOOD AXE"};
static const uint8_t lives[]={0,0,0,0,0,0,0,0,0,0,0,0,96,80,64,32,32};
static const char* nameOf(int m){
  if(!woodland&&m>=4&&m<=6)return m==4?"QUARTZ":m==5?"GLASS":"CLAY";
  return items[m];
}
static void say(const char* msg){snprintf(notice,sizeof notice,"%s",msg);noticeMs=2100;}
static bool key(Key k){return in.press&(1u<<k);}
static bool same(Cell a, Cell b){return a.x==b.x&&a.y==b.y&&a.z==b.z;}
static Cell global(Cell a){return {a.x+g.origin.x,a.y+g.origin.y,a.z+g.origin.z};}
static Cell local(Cell a){return {a.x-g.origin.x,a.y-g.origin.y,a.z-g.origin.z};}
static uint8_t &voxel(Cell v){return world[v.y][(v.z+1)*S+v.x+1];}
static int block(Cell v){
  if(!inside(v.x,v.y,v.z))return 0;
  auto m=voxel(v);return m==24?8:m>>5;
}
static void place(Cell v,int m){
  if(!inside(v.x,v.y,v.z))return;
  auto a=global(v);
  int tone=(a.x^a.y^a.z^(a.x>>1)^(a.z>>1))&1;
  voxel(v)=m==8?24:m?m*32+tone:0;
}
static uint32_t mix(uint32_t x){
  x^=x>>16;x*=0x7feb352du;x^=x>>15;x*=0x846ca68bu;return x^(x>>16);
}
static uint32_t noise(int x,int z){return mix(g.seed+uint32_t(x)*73856093u+uint32_t(z)*19349663u);}
static int terrainHeight(int x,int z){
  if(abs(x)<9&&abs(z)<9)return 4;
  int a=x>>3,b=z>>3,u=x&7,v=z&7;
  int h=(noise(a,b)%8*(8-u)+noise(a+1,b)%8*u)*(8-v)
       +(noise(a,b+1)%8*(8-u)+noise(a+1,b+1)%8*u)*v;
  return 1+(h>>6);
}
static void rebuild(){
  memset(surface,0,sizeof surface);
  woodland=g.scene==0;
  for(auto p:world){
    memset(p,255,S*S);
    for(int z=1;z<=D;z++)memset(p+z*S+1,0,D);
  }
  if(woodland){
    for(int z=0;z<D;z++)for(int x=0;x<D;x++){
      int h=terrainHeight(x+g.origin.x,z+g.origin.z);
      for(int y=0;y<Y;y++){
        int j=y+g.origin.y;
        if(j>std::max(2,h))break;
        place({x,y,z},j>h?7:j==h?1:j==h-1?2:3);
      }
    }
    for(int z=-2;z<D+2;z++)for(int x=-2;x<D+2;x++){
      int a=x+g.origin.x,b=z+g.origin.z;
      if(abs(a)<9&&abs(b)<9){
        if(!((a==0&&b==-4)||(a==-5&&b==-1)||(a==5&&b==-2)))continue;
      }else if((a&3)||(b&3)||noise(a,b)%4)continue;
      int h=terrainHeight(a,b);
      if(h<3)continue;
      h-=g.origin.y;
      for(int j=3;j<=5;j++){
        int r=j==5?1:2;
        for(int i=-r;i<=r;i++)for(int k=-r;k<=r;k++)
          if(!block({x+i,h+j,z+k}))place({x+i,h+j,z+k},5);
      }
      for(int j=1;j<=4;j++)place({x,h+j,z},4);
    }
  }else for(auto &t:templates)if(t.scene==g.scene&&t.material>=0){
    for(int y=std::min(t.b,t.e);y<=std::max(t.b,t.e);y++)
      for(int z=std::min(t.c,t.f);z<=std::max(t.c,t.f);z++)
        for(int x=std::min(t.a,t.d);x<=std::max(t.a,t.d);x++)
          place(local({x,y,z}),t.material);
  }
  for(int i=0;i<g.edits;i++)place(local(edits[i].pos),edits[i].m);
  dirty=true;
}
static bool change(Cell abspos,int m){
  int i=0;while(i<g.edits&&!same(edits[i].pos,abspos))i++;
  if(i==MAX_EDITS){say("EDIT MEMORY FULL");return false;}
  if(i==g.edits)g.edits++;
  edits[i]={abspos,uint8_t(m),{}};
  auto q=local(abspos);
  if(inside(q.x,q.y,q.z))surface[q.z&63][q.x&63]=0;
  place(q,m);dirty=true;return true;
}
static bool shift(){
  Camera &p=g.pos;
  int x=p.x<22?-32:p.x>66?32:0,z=p.z<22?-32:p.z>66?32:0;
  int y=p.y<3?-8:p.y>13?8:0;
  if(!x&&!y&&!z)return false;
  p.x-=x;p.y-=y;p.z-=z;g.origin.x+=x;g.origin.y+=y;g.origin.z+=z;
  rebuild();return true;
}
static bool add(int item,int n){
  if(!lives[item])for(auto &s:g.slots)if(s.item==item){
    int d=std::min(n,64-s.n);s.n+=d;n-=d;if(!n)return true;
  }
  for(auto &s:g.slots)if(!s.n){
    int d=lives[item]?1:std::min(n,64);
    s={uint8_t(item),uint8_t(d),lives[item]};n-=d;if(!n)return true;
  }
  return !n;
}
static int amount(int m){
  int n=0;for(auto &s:g.slots)if(s.item==m)n+=s.n;return n;
}
static void take(int m,int n){
  for(auto &s:g.slots)if(s.item==m){
    int d=std::min(n,int(s.n));s.n-=d;n-=d;if(!s.n)s={};if(!n)return;
  }
}
static void moveStack(int from,int to,bool half){
  if(from<0||to<0||from>=36||to>=36||from==to)return;
  Stack &a=g.slots[from],&b=g.slots[to];
  if(!a.n)return;
  if(!a.uses&&(!b.n||a.item==b.item)){
    int d=std::min(half?(a.n+1)/2:int(a.n),64-b.n);
    b.item=a.item;b.n+=d;a.n-=d;if(!a.n)a={};
  }else if(!half)std::swap(a,b);
}
struct Recipe {int item,n,a,na,b,nb;};
static Recipe recipe(int i){
  const Recipe list[]={{6,4,4,1},{9,4,6,2},{9,2,1,2},{8,1,woodland?6:3,4},
    {11,1,10,3,1,1},{15,1,6,3,9,2},{16,1,6,2,9,2},{12,1,3,3,9,2},
    {13,1,3,2,9,2},{14,1,3,1,9,2}};
  return list[i];
}
static bool available(int i){return woodland||(i!=0&&i!=1&&i!=5&&i!=6);}
static bool nearBench(){
  for(int i=0;i<g.edits;i++)if(edits[i].m==8){
    Cell t=local(edits[i].pos);
    float x=t.x+.5f-g.pos.x,y=t.y+.5f-g.pos.y,z=t.z+.5f-g.pos.z;
    if(x*x+y*y+z*z<=16)return true;
  }
  return false;
}
static void craft(int i){
  if(i<0||i>=10||!available(i))return;
  Recipe r=recipe(i);
  if(i>=5&&!nearBench()){say("PLACE A BENCH WITHIN 4 BLOCKS");return;}
  Stack backup[36];memcpy(backup,g.slots,sizeof backup);
  if(!g.creative){
    if(amount(r.a)<r.na||(r.nb&&amount(r.b)<r.nb)){say("NEED INGREDIENTS");return;}
    take(r.a,r.na);if(r.nb)take(r.b,r.nb);
  }
  if(!add(r.item,r.n)){memcpy(g.slots,backup,sizeof backup);say("PACK FULL");return;}
  say(nameOf(r.item));
}
static void eat(){
  int i=g.slots[g.slot].item;
  if(i!=10&&i!=11)i=amount(10)?10:11;
  if(g.food>=20){say("FULL");return;}
  if(!amount(i)){say("FIND BERRIES IN GRASS OR LEAVES");return;}
  g.food=std::min(20.f,g.food+(i==10?2:9));take(i,1);say("ATE FOOD");
}

#include "movement.h"
#include "network.h"
#include "console.h"
#include "display.h"
static void step(){
  if(page==CONSOLE){consoleStep();return;}
  if(page==PLAY&&(in.held&256)){page=CONSOLE;recall=0;lineIn[0]=0;return;}
  int d=key(RIGHT)-key(LEFT),y=in.my;
  if(key(WORKERS))workers=workers%cfg.boards+1;
  if(key(LOAD)){snapshot(false);return;}
  if(page==MENU){
    if(key(CLICK)){
      if(y>=25&&y<36)d=in.mx<96?-1:1;
      if(y>=36&&y<46)in.press|=1u<<MAP;
      if(y>=46&&y<56)workers=workers%cfg.boards+1;
      if(y>=56&&y<66)in.press|=1u<<REROLL;
      if(y>=66&&y<76)in.press|=1u<<BROWSE;
      if(y>=79&&y<92)in.press|=1u<<ENTER;
    }
    sceneChoice=(sceneChoice+d+SCENES)%SCENES;
    if(key(MAP))creativeChoice=!creativeChoice;
    if(key(REROLL))cfg.seed=mix(cfg.seed+clockMs+1);
    if(key(BROWSE))page=FILES;
    if(key(ENTER)){newGame();page=PLAY;if(cfg.quick&2)sending=0;}
    return;
  }
  if(page==FILES||page==DEAD||page==PAUSE){
    if(key(CLICK)){
      if(y>=26&&y<39)d=in.mx<96?-1:1;
      if(y>=39&&y<51)in.press|=1u<<SAVE;
      if(y>=51&&y<63){snapshot(false);return;}
      if(y>=63&&y<75)in.press|=1u<<ENTER;
      if(y>=75&&y<86)in.press|=1u<<BROWSE;
    }
    saveSlot=(saveSlot+d+3)%3;
    if(key(SAVE)&&page==PAUSE)snapshot(true);
    if(key(BROWSE)||((key(ESC)||key(ENTER))&&page==FILES))page=MENU;
    else if(key(ENTER)||key(ESC)){
      if(page==DEAD){spawn();g.health=20;g.food=20;g.vy=0;}
      page=PLAY;
    }
    return;
  }
  if(key(ESC)||key(FOCUS)){page=page==BAG?PLAY:PAUSE;return;}
  if(key(BACKPACK)){page=page==BAG?PLAY:BAG;pick=-1;return;}
  for(int i=0;i<9;i++)if(in.press&(1u<<(NUMBER+i))){
    if(page==BAG&&pick>=0){moveStack(pick,i,false);pick=-1;}
    g.slot=i;
  }
  if(page==BAG){
    if(key(CLICK)||key(USE)){
      if(in.mx>=108&&y>=15&&y<85)craft((y-15)/7);
      if(in.mx>=6&&in.mx<105&&y>=16&&y<72){
        int i=(y-16)/14*9+(in.mx-6)/11;
        if(pick<0)pick=i;else{moveStack(pick,i,key(USE));pick=-1;}
      }
    }
    return;
  }
  if(key(SAVE)){snapshot(true);return;}
  if(key(HUD))showHud=!showHud;
  if(key(MAP)){mapMode=(mapMode+1)%3;say(mapMode==1?"PLAYER ORIENTED":mapMode==2?"FIXED NORTH":"MAP HIDDEN");}
  if(key(HELP))showHelp=!showHelp;
  if(key(DEBUG))debugView=!debugView;
  if(key(DISCARD)&&!g.creative)take(g.slots[g.slot].item,1);
  g.slot=(g.slot+9-(in.wheel>0)+(in.wheel<0))%9;
  float dt=in.elapsed*.001f;advance(dt);
  if(page==PLAY){
    int target=pointedDevice();
    if(key(INTERACT)||key(MOVE_DEVICE))deviceInput(target<0?closestDevice():target);
    else if(target>=0&&(key(CLICK)||(in.held&128))){
      progress=0;if(key(CLICK))deviceInput(target);
    }else interact(dt);
  }
}
static Ack ack;
static uint32_t last;
static uint8_t response[sizeof(Ack)+sizeof tx];
static void update(){
  if(dirty){
    for(auto layer:world)for(int i=0;i<S*S;i++)if(layer[i]>=8&&layer[i]<=14)layer[i]=0;
    putActors();highest=0;worldHash=0;
    for(int y=0;y<Y;y++){
      indexLayer(y);if(count[y])highest=y;
      worldHash=crc(world[y],S*S,worldHash);
    }
    worldHash=crc(edits,g.edits*sizeof(Change),worldHash);dirty=false;
  }
  ui();
  worldCrc=crc(overlay,W*H,crc(&g,sizeof g,worldHash));
  if(!worldCrc)worldCrc=1;
  ack={in.elapsed,uint8_t(workers),uint8_t(page),g.seed,worldCrc,crc(palette,sizeof palette),in.tick};
  memcpy(response,&ack,sizeof ack);memcpy(response+sizeof ack,tx,txn);
}
static void request(Header h){
  if(h.op==5&&h.len==sizeof cfg){
    memcpy(&cfg,body,sizeof cfg);cfg.room[31]=cfg.name[23]=0;


    if(!edits||!overlay||cfg.scene>=SCENES||cfg.boards<1||cfg.boards>3||cfg.rank>=cfg.boards||
       !safeName(cfg.room)||!safeName(cfg.name)){reply(h.id,255,nullptr,0);return;}
    resident=true;sceneChoice=cfg.scene;creativeChoice=cfg.creative;workers=cfg.boards;
    showHud=true;mapMode=1;memset(older,0,sizeof older);lineIn[0]=history[0]=0;showHelp=debugView=false;page=cfg.quick&1?PLAY:MENU;
    in={};clockMs=noticeMs=saveSlot=nextPose=netState=txn=rxn=0;sending=-1;
    memset(people,0,sizeof people);memset(devices,0,sizeof devices);
    probes=misses=0;*temperature=*notice=0;newGame();update();last=millis();
  }else if(!resident)return;
  else if(h.op==6&&h.len>=sizeof in){
    Input next;memcpy(&next,body,sizeof next);
    if(next.tick==in.tick+1){
      in=next;uint32_t now=millis();
      if(cfg.quick&8)in.elapsed=33; // deterministic comparison sessions only
      else if(!cfg.rank)in.elapsed=std::clamp<uint32_t>(uint32_t(now-last),1u,160u);
      last=now;clockMs+=in.elapsed;noticeMs=std::max(0,noticeMs-int(in.elapsed));
      size_t offset=sizeof in;
      if(in.held&2048){
        if(h.len<=offset||body[offset]>80||h.len<offset+1+body[offset]){resident=false;return;}
        offset+=1+body[offset];
      }
      txn=0;mqttInput(body+offset,h.len-offset);
      step();mqttOutput();update();
    }else if(next.tick!=in.tick)return;
  }else if(h.op==7){reply(h.id,7,palette,sizeof palette);return;}
  else if(h.op==8){
    char info[500];Preferences nvs;int slots=0,peers=0,dev=0;
    if(nvs.begin("iotcraft",true)){
      for(int i=0;i<3;i++){slotKey[5]='0'+i;if(nvs.isKey(slotKey))slots|=1<<i;}
      nvs.end();
    }
    for(auto &a:people)peers+=!!*a.id;
    int lit=0,locals=0;
    for(auto &a:devices)if(*a.id){dev++;lit+=a.on;locals+=a.simulated;}
    Cell lastEdit=g.edits?edits[g.edits-1].pos:Cell{};
    int n=snprintf(info,sizeof info,
      "{\"heap\":%u,\"seed\":%u,\"scene\":%d,\"edits\":%d,\"slots\":%d,\"slot\":%d,\"status\":\"%.40s\","
      "\"peers\":%d,\"devices\":%d,\"net\":%d,\"logs\":%d,\"planks\":%d,\"origin\":[%d,%d,%d],\"health\":%d,\"hash\":%u,\"map\":%d,\"selected\":%d,\"last\":[%d,%d,%d],\"probes\":%u,\"misses\":%u,\"active\":%d,\"local\":%d}",
      unsigned(ESP.getMaxAllocHeap()),unsigned(g.seed),g.scene,g.edits,slots,saveSlot,notice,peers,dev,netState,
      amount(4),amount(6),g.origin.x,g.origin.y,g.origin.z,g.health,unsigned(worldHash),mapMode,g.slot,lastEdit.x,lastEdit.y,lastEdit.z,unsigned(probes),unsigned(misses),lit,locals);
    reply(h.id,8,info,n);return;
  }else return;
  reply(h.id,h.op,response,sizeof ack+(cfg.rank?0:txn));
}
}
static void residentRequest(Header h){resident_game::request(h);}
static Camera playerCam(){return resident_game::g.pos;}
static void compose(uint8_t* block,int first){
  for(int i=0;i<rows;i++){
    int y=(first+i)*c.size+c.rank;
    auto layer=resident_game::overlay+y*W;
    for(int x=0;x<W;x++,block++){
      if(layer[x])*block=layer[x];
      else if(!*block)*block=16+y*8/H;
    }
  }
}
