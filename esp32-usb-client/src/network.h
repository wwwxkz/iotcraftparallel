// MQTT 3.1.1 endpoint. The terminal relays opaque TCP octets to a chosen broker.
struct Avatar {
  char id[40];
  Cell at;
  uint32_t seen;
  int kind;
  bool on,simulated;
};
static Avatar people[12],devices[12];

static uint8_t rx[4096],tx[2048];
static int rxn,txn,netState,sending;
static uint32_t nextPose,nextPing;
static char temperature[16];
static bool safeName(const char* p){
  if(!p||!*p||strlen(p)>=40)return false;
  for(;*p;p++)if(!isalnum((unsigned char)*p)&&*p!='_'&&*p!='-'&&*p!='.')return false;
  return true;
}
static void octet(int b){tx[txn++]=b;}
static void word(int a){octet(a>>8);octet(a);}
static void bytes(const char* s){int n=strlen(s);memcpy(tx+txn,s,n);txn+=n;}
static void utf(const char* s){word(strlen(s));bytes(s);}
static bool packet(int type,int size){
  if(txn+size+5>int(sizeof tx))return false;
  octet(type);
  do{int d=size%128;size/=128;octet(d+(size?128:0));}while(size);
  return true;
}
static bool sendTopic(const char* topic,const char* payload){
  if(netState!=2||!packet(0x30,2+strlen(topic)+strlen(payload)))return false;
  utf(topic);bytes(payload);return true;
}
static bool sendRoom(const char* tail,const char* payload){
  char topic[160];
  snprintf(topic,sizeof topic,"iotcraft/worlds/%s/%s",cfg.room,tail);
  return sendTopic(topic,payload);
}
static const char* types[]={"Air","Grass","Dirt","Stone","QuartzBlock","GlassPane","CyanTerracotta","Water","CyanTerracotta"};
static void publishEdit(Cell a,int m){
  if(netState!=2)return;
  char json[360];
  snprintf(json,sizeof json,
    "{\"player_id\":\"%s\",\"player_name\":\"%s\",\"timestamp\":%lu,\"change\":{\"%s\":{\"x\":%d,\"y\":%d,\"z\":%d,\"block_type\":\"%s\",\"usb\":%d}}}",
    cfg.name,cfg.name,(unsigned long)clockMs,m?"Placed":"Removed",a.x,a.y,a.z,types[m],m);
  sendRoom(m?"state/blocks/placed":"state/blocks/removed",json);
}
static cJSON* field(cJSON *j,const char* k){return cJSON_GetObjectItemCaseSensitive(j,k);}
static const char* str(cJSON* j,const char* k){
  auto p=field(j,k);return cJSON_IsString(p)?p->valuestring:"";
}
static bool position(cJSON* j,Cell &a,bool array=false){
  if(!j)return false;
  int v[3];
  for(int i=0;i<3;i++){
    auto p=array?cJSON_GetArrayItem(j,i):field(j,i==0?"x":i==1?"y":"z");
    if(!cJSON_IsNumber(p)||fabs(p->valuedouble)>1000000000.)return false;
    v[i]=int(floor(p->valuedouble+.5));
  }
  a={v[0],v[1],v[2]};return true;
}
static void mark(Avatar* list,const char* id,Cell a,int kind,bool on){
  if(!safeName(id))return;
  if(list==devices)for(auto &v:devices)if(v.simulated&&!strcmp(id,v.id))return;
  for(int i=0;i<12;i++){
    auto &v=list[i];
    if(!v.id[0]||!strcmp(v.id,id)||(kind==1&&clockMs-v.seen>5000)){
      if(!same(v.at,a)||!v.id[0]||v.on!=on)dirty=true;
      strcpy(v.id,id);v.at=a;v.kind=kind;v.on=on;v.seen=clockMs;return;
    }
  }
}
static bool blinking;
static uint32_t blinkAt;
static int deviceIndex(const char* id){
  for(int i=0;i<12;i++)if(!strcmp(devices[i].id,id))return i;
  return -1;
}
static bool makeDevice(const char* id,Cell pos,int kind){
  if(!safeName(id)||deviceIndex(id)>=0)return false;
  int i=deviceIndex("");
  if(i<0)return false;
  auto &a=devices[i];a={};strcpy(a.id,id);
  a.at=pos;a.kind=kind;a.simulated=true;dirty=true;
  return true;
}
static void loadFixtures(){
  for(auto &a:devices)if(a.simulated)a={};
  for(auto &d:fixtures)if(d.scene==g.scene)
    makeDevice(d.id,{d.x,d.y+(g.scene==10),d.z},d.kind);
  blinking=g.scene==10;blinkAt=clockMs+500;
}
static void dispatch(const char* topic,char* msg){
  if(!strcmp(topic,"home/sensor/temperature")){
    snprintf(temperature,sizeof temperature,"%.1f C",atof(msg));return;
  }
  // Bound cJSON recursion on the Arduino loop stack.
  int depth=0;
  for(char* q=msg;*q;q++){
    if(*q=='{'||*q=='['){if(++depth>8)return;}
    if(*q=='}'||*q==']'){if(--depth<0)return;}
  }
  cJSON* j=cJSON_Parse(msg);if(!j)return;
  char root[88];snprintf(root,sizeof root,"iotcraft/worlds/%s/",cfg.room);
  Cell v{};
  if(!strcmp(topic,"devices/announce")){
    auto t=str(j,"device_type"),s=str(j,"state");
    if(position(field(j,"location"),v))
      mark(devices,str(j,"device_id"),v,!strcmp(t,"door")?3:!strcmp(t,"sensor")?4:2,
           !strcasecmp(s,"on")||!strcasecmp(s,"open"));
  }else if(!strncmp(topic,root,strlen(root))&&strcmp(str(j,"player_id"),cfg.name)){
    const char* tail=topic+strlen(root);
    if(!strncmp(tail,"players/",8)&&strstr(tail,"/pose")&&position(field(j,"pos"),v,true)){
      mark(people,str(j,"player_id"),v,1,true);
    }else if(!strcmp(tail,"state/blocks/placed")||!strcmp(tail,"state/blocks/removed")){
      bool put=!strcmp(tail,"state/blocks/placed");
      auto spec=field(field(j,"change"),put?"Placed":"Removed");
      if(position(spec,v)){
        int m=0;
        if(put){
          for(int i=1;i<=7;i++)if(!strcmp(str(spec,"block_type"),types[i]))m=i;
          if(cJSON_IsNumber(field(spec,"usb"))&&field(spec,"usb")->valueint==8)m=8;
        }
        if(!put||m)change(v,m);
      }
    }else if(!strcmp(tail,"usb/request")&&cfg.quick&2){
      sending=0;
    }else if(!strcmp(tail,"usb/region")&&!(cfg.quick&2)){
      auto seed=field(j,"seed"),scene=field(j,"scene");
      if(cJSON_IsNumber(seed)&&cJSON_IsNumber(scene)&&scene->valueint>=0&&scene->valueint<SCENES&&
         seed->valuedouble>=0&&seed->valuedouble<=4294967295.){
        uint32_t k=uint32_t(seed->valuedouble);
        if(k!=g.seed||g.scene!=scene->valueint){
          cfg.seed=k;sceneChoice=scene->valueint;newGame();say("JOINED HOST WORLD");
        }
      }
    }
  }
  cJSON_Delete(j);
}
static void mqttInput(uint8_t* src,int length){
  if(!in.network){
    if(netState){memset(people,0,sizeof people);for(auto &a:devices)if(!a.simulated)a={};dirty=true;}
    netState=rxn=0;return;
  }
  if(!netState){
    netState=1;rxn=0;sending=-1;nextPing=clockMs+5000;
    packet(16,12+strlen(cfg.name));utf("MQTT");octet(4);octet(2);word(30);utf(cfg.name);
  }
  if(rxn+length>int(sizeof rx)){netState=-1;return;}
  memcpy(rx+rxn,src,length);rxn+=length;
  while(rxn>=2){
    int n=0,k=1,shift=0;
    for(;;){
      if(k>=rxn)return;
      if(k>4){netState=-1;return;}
      int b=rx[k++];n|=(b&127)<<shift;shift+=7;
      if(!(b&128))break;
    }
    if(n+k>int(sizeof rx)){netState=-1;return;}
    if(n+k>rxn)return;
    if(rx[0]==32&&n==2&&rx[k+1]==0){
      netState=2;
      char root[88];snprintf(root,sizeof root,"iotcraft/worlds/%s/#",cfg.room);
      const char* l[]={root,"devices/announce","home/sensor/temperature"};
      int len=2;for(auto t:l)len+=strlen(t)+3;
      packet(0x82,len);word(1);for(auto t:l){utf(t);octet(0);}
    }else if(rx[0]==0x90&&netState==2){
      if(cfg.quick&2)sending=0;else sendRoom("usb/request","{}");
    }else if(rx[0]==0x30&&n>2){
      int t=rx[k]*256+rx[k+1];
      if(t<160&&t+2<=n){
        char topic[160];memcpy(topic,rx+k+2,t);topic[t]=0;
        memmove(rx+k,rx+k+2+t,n-2-t);rx[k+n-2-t]=0;
        dispatch(topic,(char*)(rx+k));
      }
    }
    rxn-=k+n;memmove(rx,rx+k+n,rxn);
  }
}
static void mqttOutput(){
  if(blinking&&clockMs>=blinkAt){
    for(auto &a:devices)if(a.simulated&&a.kind==2){a.on=!a.on;dirty=true;}
    blinkAt=clockMs+500;
  }
  for(auto &a:people)if(*a.id&&clockMs-a.seen>5000){a.id[0]=0;dirty=true;}
  if(netState!=2)return;
  if(clockMs>=nextPing){packet(0xc0,0);nextPing=clockMs+5000;}
  if(page==MENU)return;
  char msg[300];
  if(sending==0){
    snprintf(msg,sizeof msg,"{\"seed\":%lu,\"scene\":%d}",(unsigned long)g.seed,g.scene);
    sendRoom("usb/region",msg);
  }
  if(sending>=0){
    for(int i=0;i<3&&sending<g.edits;i++,sending++)publishEdit(edits[sending].pos,edits[sending].m);
    if(sending>=g.edits)sending=-1;
  }
  if(clockMs>=nextPose){
    nextPose=clockMs+150;
    char path[80];snprintf(path,sizeof path,"players/%s/pose",cfg.name);
    snprintf(msg,sizeof msg,
      "{\"player_id\":\"%s\",\"player_name\":\"%s\",\"pos\":[%.2f,%.2f,%.2f],\"yaw\":%.3f,\"pitch\":%.3f,\"ts\":%lu}",
      cfg.name,cfg.name,g.pos.x-.5f+g.origin.x,g.pos.y-.5f+g.origin.y,g.pos.z-.5f+g.origin.z,
      -g.pos.yaw,g.pos.pitch,(unsigned long)clockMs);
    sendRoom(path,msg);
  }
}
static int closestDevice(){
  int best=-1;float distance=64;
  for(int i=0;i<12;i++)if(*devices[i].id){
    Cell t=local(devices[i].at);
    float x=t.x+.5f-g.pos.x,y=t.y+.5f-g.pos.y,z=t.z+.5f-g.pos.z;
    float d=x*x+y*y+z*z;
    if(d<distance){best=i;distance=d;}
  }
  return best;
}
static int pointedDevice(){
  const auto &p=g.pos;
  float dx=sinf(p.yaw)*cosf(p.pitch),dy=sinf(p.pitch),dz=-cosf(p.yaw)*cosf(p.pitch);
  int best=-1;float depth=8;
  for(int i=0;i<12;i++)if(*devices[i].id){
    Cell t=local(devices[i].at);
    float x=t.x+.5f-p.x,y=t.y+.5f-p.y,z=t.z+.5f-p.z;
    if(devices[i].kind==3)y+=.5f;
    float along=x*dx+y*dy+z*dz;
    if(along>=0&&along<depth&&x*x+y*y+z*z-along*along<=(devices[i].kind==3?1.1f:.49f)){best=i;depth=along;}
  }
  return best;
}
static void deviceInput(int i){
  if(i<0){say("NO DEVICE WITHIN 8 BLOCKS");return;}
  auto &a=devices[i];char topic[90],payload[100];
  if(key(MOVE_DEVICE)){
    Cell hit,v;
    if(!aim(hit,v)){say("AIM AT A SURFACE");return;}
    a.at=global(placement(hit,v));
    snprintf(topic,sizeof topic,"home/%s/position/set",a.id);
    snprintf(payload,sizeof payload,"{\"x\":%d,\"y\":%d,\"z\":%d}",a.at.x,a.at.y,a.at.z);
  }else{
    if(a.kind==4){say(temperature);return;}
    bool next=!a.on;
    snprintf(topic,sizeof topic,"home/%s/%s",a.id,a.kind==3?"door":"light");
    strcpy(payload,a.kind==3?(next?"OPEN":"CLOSE"):(next?"ON":"OFF"));
  }
  if(a.simulated||sendTopic(topic,payload)){
    if(!key(MOVE_DEVICE))a.on=!a.on;
    dirty=true;say(a.simulated?"LOCAL DEVICE UPDATED":"DEVICE COMMAND SENT");
  }else say("DEVICE SEND FAILED");
}
static void putActors(){
  for(auto list:{people,devices})for(int i=0;i<12;i++){
    auto &a=list[i];if(!*a.id)continue;
    Cell v=local(a.at);
    for(int h=0;h<(a.kind==1||a.kind==3?2:1);h++){
      Cell b=v;b.y+=a.kind==1?-h:h;
      if(inside(b.x,b.y,b.z)&&voxel(b)==0)voxel(b)=a.kind==1?8+h:a.kind==2?10+a.on:a.kind==3?12+a.on:14;
    }
  }
}
