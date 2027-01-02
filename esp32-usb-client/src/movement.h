static bool clear(float x,float y,float z){
  for(int j=int(floorf(y-1.6f+.0001f));j<=int(floorf(y+.2f-.0001f));j++)
    for(int k=int(z-.2999f);k<=int(z+.2999f);k++)
      for(int i=int(x-.2999f);i<=int(x+.2999f);i++){
        int m=block({i,j,k});
        if(m&&m!=7)return false;
        if(inside(i,j,k)&&voxel({i,j,k})==12)return false;
      }
  return true;
}
static bool slide(int axis,float d){
  if(d==0)return true;
  auto &p=g.pos;
  float &v=axis==0?p.x:axis==1?p.y:p.z;
  float old=v;v+=d;
  if(clear(p.x,p.y,p.z))return true;
  float l=0,h=1;
  for(int i=0;i<10;i++){
    float m=(l+h)*.5f;v=old+m*d;
    if(clear(p.x,p.y,p.z))l=m;else h=m;
  }
  v=old+l*d;return false;
}
static void spawn(){
  g.origin={-44,0,-44};g.pos={44.5f,6.6f,45.5f,0,-.12f,0,1};g.vy=0;
  if(g.scene)for(auto &t:templates)if(t.scene==g.scene){
    if(t.material==-1){g.pos.x=t.a+44.5f;g.pos.y=t.b+.5f;g.pos.z=t.c+44.5f;}
    if(t.material==-2){g.pos.yaw=-(t.a*2+t.b)*.017453293f;g.pos.pitch=t.c*.017453293f;}
  }
  rebuild();
  auto &p=g.pos;
  if(g.scene==5||g.scene==6){p.y=2.6f;p.z=44.5f;}
  else if(g.scene==9){p.x=50.5f;p.z=51.5f;p.y=2.6f;}
  else if(g.scene==10){p.y=2.6f;p.z=50.5f;}
  else if(!g.creative||!clear(p.x,p.y,p.z)){
    for(int y=15;y>=0;y--)if(block({int(p.x),y,int(p.z)})){p.y=y+2.6f;break;}
  }
  shift();grounded=!clear(p.x,p.y-.004f,p.z);
}
static void newGame(){
  memset(&g,0,sizeof g);g.scene=sceneChoice;g.seed=cfg.seed;
  g.creative=g.flight=creativeChoice;g.health=20;g.food=20;g.clock=200;
  if(g.creative){for(int i=1;i<=8;i++)add(i,64);}
  else if(!g.scene){add(10,3);g.slot=1;}
  else for(auto &t:templates)if(t.scene==g.scene&&t.material==-3)add(t.a,t.b);
  loadFixtures();spawn();progress=0;lastJump=0;pick=-1;uiLevel=-1;
}
static void advance(float dt){
  auto &p=g.pos;
  p.yaw=remainderf(p.yaw+in.dx*.003f,6.2831853f);
  p.pitch=std::clamp(p.pitch-in.dy*.003f,-1.51f,1.51f);
  int f=!!(in.held&1)-!!(in.held&2),s=!!(in.held&8)-!!(in.held&4);
  int lift=!!(in.held&16)-!!(in.held&32);
  bool swim=block({int(p.x),int(p.y-1),int(p.z)})==7;
  float speed=(in.held&64)&&g.food>3?12:5;
  if(swim&&!g.flight)speed*=.55f;
  float step=speed*(f&&s?.70710678f:1);
  float sn=sinf(p.yaw),cs=cosf(p.yaw);
  if(key(FLY)||(key(SPACE)&&lastJump&&clockMs-lastJump<=250)){
    g.flight=!g.flight;g.vy=0;lastJump=0;say(g.flight?"FLYING":"WALKING");
  }else if(key(SPACE)&&(grounded||g.flight)){
    if(!g.flight)g.vy=5.5f;
    lastJump=clockMs;
  }
  for(float left=dt;left>.00001f;left-=.01f){
    float h=std::min(.01f,left);
    slide(0,(f*sn+s*cs)*step*h);slide(2,(s*sn-f*cs)*step*h);
    if(g.flight)g.vy=speed*lift;
    else if(swim)g.vy=lift?lift*3.f:-.6f;
    else g.vy=std::max(-24.f,g.vy-9.81f*h);
    if(!slide(1,g.vy*h)){
      if(!g.creative&&g.vy< -8.5f)g.health-=int(g.vy*g.vy/19.62f-3);
      g.vy=0;
    }
    shift();
    if(g.scene&&!g.flight&&p.y+g.origin.y< -40){
      spawn();if(!g.creative)g.health-=4;say("VOID - RETURNED TO SPAWN");break;
    }
  }
  grounded=!g.flight&&g.vy<=0&&!clear(p.x,p.y-.004f,p.z);
  g.clock=fmodf(g.clock+dt,600.f);
  if(!g.creative){
    g.food=std::max(0.f,g.food-dt*(.018f+((f||s)?speed*.003f:0)+(progress?.045f:0)));
    g.hunger=g.food==0?g.hunger+dt:0;
    g.heal=g.food>=15&&g.health<20?g.heal+dt:0;
    if(g.hunger>=4){g.health--;g.hunger=0;}
    if(g.heal>=3){g.health++;g.food-=.5f;g.heal=0;}
    if(g.health<=0){g.health=0;page=DEAD;}
  }
}
static bool aim(Cell &hit,Cell &prev){
  auto &p=g.pos;
  float dx=sinf(p.yaw)*cosf(p.pitch),dy=sinf(p.pitch),dz=-cosf(p.yaw)*cosf(p.pitch);
  int a=dx>=0?1:-1,b=dy>=0?1:-1,d=dz>=0?1:-1;
  hit={int(p.x),int(p.y),int(p.z)};
  float u=1/fmaxf(fabsf(dx),.00002f),v=1/fmaxf(fabsf(dy),.00002f),w=1/fmaxf(fabsf(dz),.00002f);
  float tx=(a>0?hit.x+1-p.x:p.x-hit.x)*u,ty=(b>0?hit.y+1-p.y:p.y-hit.y)*v,
        tz=(d>0?hit.z+1-p.z:p.z-hit.z)*w;
  while(std::min(tx,std::min(ty,tz))<=8){
    prev=hit;
    if(tx<ty&&tx<tz){hit.x+=a;tx+=u;}
    else if(ty<tz){hit.y+=b;ty+=v;}
    else {hit.z+=d;tz+=w;}
    if(!inside(hit.x,hit.y,hit.z))return false;
    if(block(hit))return true;
  }
  return false;
}
static bool overlaps(Cell v){
  auto &p=g.pos;
  return v.x<p.x+.3f&&v.x+1>p.x-.3f&&v.z<p.z+.3f&&v.z+1>p.z-.3f&&
         v.y<p.y+.2f&&v.y+1>p.y-1.599f;
}
static Cell placement(Cell hit,Cell previous){
  Cell top={hit.x,hit.y+1,hit.z};
  return inside(top.x,top.y,top.z)&&!block(top)?top:previous;
}
static void publishEdit(Cell a,int m);
static void interact(float dt){
  Cell hit,prev;
  Stack &held=g.slots[g.slot];
  bool found=aim(hit,prev);
  if(key(EAT))eat();
  if(key(USE)){
    if(found&&block(hit)==8&&nearBench()){page=BAG;pick=-1;return;}
    if(held.item==10||held.item==11){eat();return;}
    if(!found||!held.item||held.item>8){say("AIM AT A BLOCK AND HOLD MATERIAL");return;}
    prev=placement(hit,prev);
    if(overlaps(prev)){say("STEP BACK");return;}
    int m=held.item;
    if(change(global(prev),m)){
      publishEdit(global(prev),m);
      if(!g.creative&&!--held.n)held={};
    }
    progress=0;return;
  }
  if(!found||(!(in.held&128)&&!key(CLICK))){progress=0;return;}
  Cell at=global(hit);int m=block(hit),t=held.item;
  if(!same(at,digging)||digSlot!=g.slot){progress=0;digging=at;digSlot=g.slot;}
  float duration=m==3?(t==12?.25f:t==15?.48f:2.4f):
    m==8||(woodland&&(m==4||m==6))?(t==13?.18f:t==16?.35f:1.05f):
    m<=2?(t==14?.13f:.55f):.32f;
  progress+=g.creative?(key(CLICK)?1:dt/.15f):dt/duration;
  if(progress<1)return;
  progress=0;
  if(!g.creative){
    Stack backup[36];memcpy(backup,g.slots,sizeof backup);
    bool forage=m==1||(woodland&&m==5);
    if(!add(m,1)||(forage&&g.harvest%3==0&&!add(10,1))||!change(at,0)){
      memcpy(g.slots,backup,sizeof backup);say("PACK OR EDIT MEMORY FULL");return;
    }
    g.harvest+=forage;
    if(held.uses&&!--held.uses){held={};say("TOOL BROKE");}
  }else if(!change(at,0))return;
  publishEdit(at,0);
}

// A save is a seed, player state and sparse modifications, never a framebuffer.
static constexpr uint32_t version=0x53563131;
static char slotKey[]="world0";
static bool snapshot(bool writing){
  slotKey[5]='0'+saveSlot;
  Preferences memory;
  if(!memory.begin("iotcraft",!writing)){say("NO SAVE OR NVS UNAVAILABLE");return false;}
  size_t n=writing?8+sizeof g+sizeof(Change)*g.edits:memory.getBytesLength(slotKey);
  if(n<8+sizeof g||n>8+sizeof g+sizeof(Change)*MAX_EDITS){memory.end();say("NO VALID SAVE");return false;}
  uint8_t *buf=(uint8_t*)malloc(n);
  if(!buf){memory.end();say("SAVE TOO LARGE");return false;}
  uint32_t *head=(uint32_t*)buf;
  bool ok=false;
  if(writing){
    memcpy(buf+8,&g,sizeof g);memcpy(buf+8+sizeof g,edits,n-8-sizeof g);
    head[0]=version;head[1]=crc(buf+8,n-8);
    ok=memory.putBytes(slotKey,buf,n)==n;
    if(ok){
      memset(buf,0,n);
      ok=memory.getBytes(slotKey,buf,n)==n&&head[0]==version&&head[1]==crc(buf+8,n-8);
    }
    say(ok?"SAVED ON ESP32":"NVS FULL - SAVE FAILED");
  }else if(memory.getBytes(slotKey,buf,n)==n&&head[0]==version&&head[1]==crc(buf+8,n-8)){
    Save &s=*(Save*)(buf+8);
    if(s.edits>=0&&s.edits<=MAX_EDITS&&n==8+sizeof g+sizeof(Change)*s.edits&&
       s.scene>=0&&s.scene<SCENES&&s.slot>=0&&s.slot<9){
      g=s;loadFixtures();memcpy(edits,buf+8+sizeof g,n-8-sizeof g);rebuild();page=PLAY;
      uiLevel=-1;grounded=!clear(g.pos.x,g.pos.y-.005f,g.pos.z);ok=true;say("LOADED");
    }
  }
  if(!writing&&!ok)say("SAVE CHECK FAILED");
  free(buf);memory.end();return ok;
}
