// The PC forwards text input. Editing, history and execution live on each board.
static char lineIn[71],history[71];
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
  if(cmd("look")&&n==3){
    g.pos.yaw=-float(a[0]%360)*.017453293f;
    g.pos.pitch=std::clamp(a[1]*.017453293f,-1.51f,1.51f);
  }else if((cmd("tp")||cmd("teleport"))&&n==4){
    Cell old=g.origin;
    g.origin={a[0]-44,a[1]-7,a[2]-44};rebuild();
    if(!clear(44.5f,7.5f,44.5f)){g.origin=old;rebuild();say("DESTINATION BLOCKED");return;}
    g.pos.x=44.5f;g.pos.y=7.5f;g.pos.z=44.5f;g.vy=0;grounded=false;
  }else if(give&&n==3&&a[0]>0&&a[0]<=2304){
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
  if(in.held&1024)strcpy(lineIn,history);
  int size=strlen(lineIn);
  if((in.held&512)&&size)size--;
  if(in.held&2048){
    for(int i=0;i<body[sizeof in]&&size<70;i++){
      char ch=body[sizeof in+1+i];
      if(isalnum((unsigned char)ch)||ch==' '||ch=='-'||ch=='_')lineIn[size++]=ch;
    }
  }
  lineIn[size]=0;
  if(key(ENTER)){
    page=PLAY;strcpy(history,lineIn);execute(lineIn);
  }
}
