// The PC forwards text input. Editing, history and execution live on each board.
static char lineIn[71],history[71];
static char older[3][71];
static int recall;
static int material(const char *s){
  char name[32]={};int j=0;
  while(*s&&j<31){if(*s!='_')name[j++]=*s;s++;}
  if(*s)return -1;
  for(int m=1;m<=8;m++)if(!strcasecmp(name,types[m])||!strcasecmp(name,nameOf(m)))return m;
  return -1;
}
static void execute(char *s){
  char *args[9],*ctx=nullptr;int n=0;
  for(auto p=strtok_r(s," ",&ctx);p;p=strtok_r(nullptr," ",&ctx)){
    if(n==9){say("TOO MANY ARGUMENTS");return;}
    args[n++]=p;
  }
  if(!n)return;
  auto cmd=[&](const char* name){return !strcasecmp(args[0],name);};
  if(cmd("history")){say(older[0][0]?older[0]:"NO HISTORY");return;}
  if(cmd("mqtt")&&n==2&&!strcasecmp(args[1],"status")){say(netState==2?"MQTT ONLINE":"MQTT OFFLINE");return;}
  if(cmd("blink")&&n==2&&(!strcasecmp(args[1],"start")||!strcasecmp(args[1],"stop"))){
    blinking=!strcasecmp(args[1],"start");blinkAt=clockMs+500;say(blinking?"LOCAL BLINK ON":"LOCAL BLINK OFF");return;
  }
  if(cmd("spawn")||cmd("spawn_door")||cmd("move")){
    if(n!=5||!safeName(args[1])){say("EXPECTED DEVICE ID AND X Y Z");return;}
    int xyz[3];
    for(int i=0;i<3;i++){
      char* end=nullptr;
      double v=strtod(args[2+i],&end);
      if(*end||strspn(args[2+i],"-0123456789.")!=strlen(args[2+i])||v< -100000||v>100000){
        say("INVALID LOCATION");return;
      }
      xyz[i]=int(floor(v+.5));
    }
    Cell target={xyz[0],xyz[1],xyz[2]};
    if(cmd("move")){
      int i=deviceIndex(args[1]);
      if(i<0||!devices[i].simulated){say("LOCAL DEVICES ONLY");return;}
      devices[i].at=target;dirty=true;
    }else if(!makeDevice(args[1],target,cmd("spawn")?2:3)){say("DUPLICATE OR FULL");return;}
    say("OK");return;
  }
  if((cmd("player_move")||cmd("tp")||cmd("teleport")||cmd("look"))&&n==(cmd("look")?3:4)){
    float q[3]={};
    for(int i=1;i<n;i++){
      char *end=nullptr;
      if(strspn(args[i],"-0123456789.")!=strlen(args[i])){say("INVALID COORDINATE");return;}
      q[i-1]=strtof(args[i],&end);
      if(*end||fabsf(q[i-1])>100000){say("INVALID COORDINATE");return;}
    }
    if(cmd("look")){
      g.pos.yaw=-remainderf(q[0],360.f)*.017453293f;
      g.pos.pitch=std::clamp(q[1]*.017453293f,-1.51f,1.51f);
    }else{
      Cell old=g.origin;
      g.origin={int(floorf(q[0]))-44,int(floorf(q[1]))-7,int(floorf(q[2]))-44};rebuild();
      float x=q[0]-g.origin.x+.5f,y=q[1]-g.origin.y+.5f,z=q[2]-g.origin.z+.5f;
      if(!clear(x,y,z)){g.origin=old;rebuild();say("DESTINATION BLOCKED");return;}
      g.pos.x=x;g.pos.y=y;g.pos.z=z;g.vy=0;grounded=false;
    }
    say("OK");return;
  }
  if(cmd("help")){say("TP LOOK GIVE PLACE WALL REMOVE LIST SAVE LOAD");return;}
  if(cmd("list")||cmd("get_multiplayer_status")){
    int peers=0,devicesHere=0;
    for(auto &a:people)peers+=!!*a.id;
    for(auto &a:devices)devicesHere+=!!*a.id;
    snprintf(notice,sizeof notice,"%s  PEERS %d  DEVICES %d",netState==2?"ONLINE":"OFFLINE",peers,devicesHere);
    noticeMs=3000;return;
  }
  if(cmd("clear")){noticeMs=0;return;}
  bool give=cmd("give"),wall=cmd("wall"),put=cmd("place"),remove=cmd("remove");
  int start=give||put||wall?2:1;
  if(n<start){say("MISSING MATERIAL");return;}
  int m=start==2?material(args[1]):0;
  if(m<0){say("UNKNOWN MATERIAL");return;}
  int a[8]={};
  for(int i=start;i<n;i++){
    char *end=nullptr;
    long v=strtol(args[i],&end,10);
    if(*end||v< -100000||v>100000){say("EXPECTED INTEGER WITHIN 100000");return;}
    a[i-start]=v;
  }
  if((cmd("save")||cmd("load"))&&n==2&&a[0]>=1&&a[0]<=3){
    saveSlot=a[0]-1;snapshot(cmd("save"));return;
  }
  if(give&&n==3&&a[0]>0&&a[0]<=2304){
    Stack backup[36];memcpy(backup,g.slots,sizeof backup);
    if(!add(m,a[0])){memcpy(g.slots,backup,sizeof backup);say("PACK FULL");return;}
  }else if((wall&&n==8)||(put&&n==5)||(remove&&n==4)){
    if(wall&&in.network){say("WALL IS OFFLINE ONLY");return;}
    if(!wall)for(int i=0;i<3;i++)a[i+3]=a[i];
    int64_t volume=1;
    for(int i=0;i<3;i++){
      if(a[i]>a[i+3])std::swap(a[i],a[i+3]);
      volume*=a[i+3]-a[i]+1;
    }
    if(volume>MAX_EDITS){say("TOO MANY BLOCKS");return;}
    // Count previously edited cells so a rejected wall cannot partially commit.
    for(int i=0;i<g.edits;i++){
      auto t=edits[i].pos;
      if(t.x>=a[0]&&t.x<=a[3]&&t.y>=a[1]&&t.y<=a[4]&&t.z>=a[2]&&t.z<=a[5])volume--;
    }
    if(g.edits+volume>MAX_EDITS){say("EDIT MEMORY FULL");return;}
    for(int y=a[1];y<=a[4];y++)for(int z=a[2];z<=a[5];z++)for(int x=a[0];x<=a[3];x++)
      if(m&&m!=7&&overlaps(local({x,y,z}))){say("STEP BACK");return;}
    for(int y=a[1];y<=a[4];y++)for(int z=a[2];z<=a[5];z++)for(int x=a[0];x<=a[3];x++){
      change({x,y,z},m);publishEdit({x,y,z},m);
    }
  }else{say("INVALID COMMAND - TRY HELP");return;}
  say("OK");
}
static void consoleStep(){
  if(key(ESC)||key(FOCUS)||(in.held&256)){page=PLAY;return;}
  if(in.held&1024){
    strcpy(lineIn,recall?older[recall-1]:history);
    if(recall<3&&older[recall][0])recall++;
  }
  int size=strlen(lineIn);
  if((in.held&512)&&size)size--;
  if(in.held&2048){
    for(int i=0;i<body[sizeof in]&&size<70;i++){
      char ch=body[sizeof in+1+i];
      if(isalnum((unsigned char)ch)||ch==' '||ch=='-'||ch=='_'||ch=='.')lineIn[size++]=ch;
    }
  }
  lineIn[size]=0;
  if(key(ENTER)){
    page=PLAY;
    if(*lineIn){
      strcpy(older[2],older[1]);strcpy(older[1],older[0]);strcpy(older[0],history);
      strcpy(history,lineIn);execute(lineIn);
    }
  }
}
