// 3 x 5 glyphs, top row in the most significant bits.
static void box(int x,int y,int w,int h,int col){
  int l=std::max(x,0),r=std::min(x+w,W);
  if(l<r)for(int j=std::max(y,0);j<std::min(y+h,H);j++)memset(overlay+j*W+l,col,r-l);
}
static void label(int x,int y,int col,const char* fmt,...){
  static const char keys[]="ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-./:+<>?";
  static const uint16_t font[]={
    0x2bed,0x6bae,0x7927,0x6b6e,0x79a7,0x79a4,0x796f,0x5bed,0x7497,0x124e,
    0x5bad,0x4927,0x5fed,0x5f7d,0x7b6f,0x7be4,0x7b7b,0x6bad,0x79cf,0x7492,
    0x5b6f,0x5b6a,0x5bfd,0x5aad,0x5a92,0x72a7,
    0x7b6f,0x3497,0x73e7,0x73cf,0x5bc9,0x79cf,0x79ef,0x7249,0x7bef,0x7bcf,
    0x1c0,2,0x12a4,0x410,0x5d0,0x2a22,0x222a,0x7282};
  char t[68];va_list ap;va_start(ap,fmt);vsnprintf(t,sizeof t,fmt,ap);va_end(ap);
  for(auto p=t;*p;p++,x+=4){
    auto f=strchr(keys,toupper(*p));if(!f)continue;
    int bits=font[f-keys];
    for(int i=0;i<15;i++)if(bits&(16384>>i))box(x+i%3,y+i/3,1,1,col);
  }
}
static void colors(){
  int light=std::clamp(int(7+5*sinf(g.clock*.006283185f)),3,10);
  if(uiLevel==light)return;
  uiLevel=light;
  const int base[]={0x93d7ff,0x71bf55,0xad7751,0x9ca5af,woodland?0x915733:0xfff4e4,
    woodland?0x367739:0xb6f8ff,woodland?0xd89e59:0x326875,0x317bef};
  const int ui[]={0,0x101b2b,0xf5f8ee,0x66e1b4,0xffcd6c,0xe36151,0x294158,0x8ba9bd,
    0xf0af72,0xa574ef,0x706554,0xffdc27,0xa0593f,0x51bc75,0x3ce2ee,0};
  for(int n=0;n<256;n++)for(int k=0;k<3;k++){
    auto ch=[k](int rgb){return (rgb>>(16-8*k))&255;};
    int m=n>>5,b=ch(base[m]);
    if(n<16)b=ch(ui[n]);
    else if(n<24)b=(b+(255-b)*(n-16)/8)*light/10;
    else if(n<32)b=ch(0xe4a247)*(10-(n&3))*light/100;
    else if(m==7||(m==5&&!woodland)){
      int a=m==7?5:3;
      b=(b*a+ch(base[(n>>2)&7])*(10-a))*(10-(n&3))*light/1000;
    }else b=b*(20-((n>>3)&3)*2-(n&1)-((n>>1)&3))*light/200;
    palette[n][k]=b;
  }
}
static void panel(const char* title){
  box(17,9,158,90,1);box(17,9,158,1,3);label(26,16,3,"%s",title);
}
// Inverse of the ray generator's focal projection. Draw the twelve cube edges.
static void targetBox(){
  Cell hit,prev;
  if(!g.slots[g.slot].n||!aim(hit,prev)||overlaps(placement(hit,prev)))return;
  auto &p=g.pos;
  float sn=sinf(p.yaw),cs=cosf(p.yaw),sp=sinf(p.pitch),cp=cosf(p.pitch);
  int u[8],v[8];
  for(int i=0;i<8;i++){
    float x=hit.x+(i&1)-p.x,y=hit.y+((i>>1)&1)-p.y,z=hit.z+(i>>2)-p.z;
    float f=x*sn-z*cs,d=f*cp+y*sp;
    if(d<.4f)return;
    u[i]=lroundf(95.5f+111*(x*cs+z*sn)/d);
    v[i]=lroundf(53.5f-111*(y*cp-f*sp)/d);
  }
  for(int i=0;i<8;i++)for(int bit:{1,2,4})if(!(bit&i)){
    int dx=u[i+bit]-u[i],dy=v[i+bit]-v[i],n=std::max(1,std::max(abs(dx),abs(dy)));
    for(int j=0;j<=n;j++)box(u[i]+dx*j/n,v[i]+dy*j/n,1,1,3);
  }
}
static uint8_t topColor(int x,int z){
  if(unsigned(x)>=D||unsigned(z)>=D)return 1;
  probes++;
  auto &slot=surface[z&63][x&63];
  int tag=128|((x>>6)<<5)|((z>>6)<<6);
  int y;
  if(!(cfg.quick&4)&&(slot&224)==tag)y=(slot&31)-1;
  else{
    misses++;
    for(y=Y-1;y>=0&&!block({x,y,z});--y){}
    if(!(cfg.quick&4))slot=tag|(y+1);
  }
  if(y<0)return 1;
  int m=block({x,y,z});
  if(m==8)return 24;
  if(m==7||(!woodland&&m==5))return m*32;
  int shade=std::clamp((16-y-g.origin.y)/5,0,3);
  return m*32+shade*8;
}
static void ui(){
  memset(overlay,0,W*H);colors();
  auto &p=g.pos;
  if(page==MENU){
    panel("IOTCRAFT   /   ESP32");
    label(26,28,4,"< %s >",scenes[sceneChoice]);
    label(26,38,2,"TAB   %s",creativeChoice?"CREATIVE":"SURVIVAL");
    label(26,48,2,"F6    %d BOARDS",workers);
    label(26,58,2,"R     SEED %lu",(unsigned long)cfg.seed);
    label(26,68,2,"L     SAVES");
    box(25,79,142,12,6);label(32,83,3,"ENTER   START WORLD");
  }else if(page==CONSOLE){
    panel("CONSOLE   /   UP RECALL");
    label(26,28,2,"TP X Y Z    LOOK YAW PITCH");
    label(26,38,2,"GIVE TYPE N    REMOVE X Y Z");
    label(26,48,2,"PLACE TYPE X Y Z    WALL TYPE ...");
    label(26,58,2,"SAVE 1-3   LOAD 1-3   LIST");
    box(21,72,148,19,6);
    label(23,75,3,"> %.34s",lineIn);
    if(strlen(lineIn)>34)label(23,83,3,"%.36s",lineIn+34);
  }else if(page==BAG){
    box(2,2,188,104,1);label(6,6,3,"PACK   /   E TO CLOSE");
    for(int i=0;i<36;i++){
      auto s=g.slots[i];int x=6+11*(i%9),y=16+14*(i/9);
      box(x,y,10,13,pick==i?4:g.slot==i?3:6);
      if(!s.n)continue;
      box(x+1,y+1,8,5,s.item<8?s.item*32:s.item==8?24:s.item==10?5:4);
      label(x+1,y+7,2,"%d",s.n);
    }
    int i=(in.my-16)/14*9+(in.mx-6)/11;
    if(in.mx<6||in.mx>=105||in.my<16||in.my>=72)i=g.slot;
    auto s=g.slots[i];label(6,76,4,"%s  WEAR %d",nameOf(s.item),s.uses);
    label(110,6,3,"CRAFT %s",nearBench()?"+BENCH":"");
    for(i=0;i<10;i++)if(available(i)){
      auto r=recipe(i);bool hover=in.mx>=108&&in.my>=15+7*i&&in.my<22+7*i;
      label(110,16+7*i,hover?4:amount(r.a)>=r.na&&amount(r.b)>=r.nb?2:7,"%d %s",r.n,nameOf(r.item));
      if(hover){
        label(6,87,3,"NEED %d %s",r.na,nameOf(r.a));
        if(r.nb)label(74,87,3,"+ %d %s",r.nb,nameOf(r.b));
      }
    }
  }else if(page!=PLAY){
    panel(page==PAUSE?"PAUSED":page==DEAD?"YOU DIED":"ESP32 SAVES");
    label(26,30,4,"< SLOT %d >",saveSlot+1);
    if(page!=DEAD&&page!=FILES)label(26,42,2,"F5   SAVE");
    label(26,54,2,"F9   LOAD");
    label(26,66,2,"ENTER  %s",page==DEAD?"RESPAWN":page==FILES?"BACK":"RESUME");
    label(26,78,2,"L   MAIN MENU");
  }else if(showHud){
    targetBox();
    box(93,54,7,1,2);box(96,51,1,7,2);
    if(progress>0)box(89,59,int(14*progress),2,4);
    box(0,0,W,8,1);
    label(3,2,3,"%dP %dFPS  %s  %s",workers,1000/std::max(1,int(in.elapsed)),g.flight?"FLY":"WALK",netState==2?"ONLINE":"");
    if(!g.creative){box(143,2,g.health,4,5);box(167,2,int(g.food),4,4);}
    for(int i=0;i<9;i++){
      int x=38+i*13;auto s=g.slots[i];
      box(x,95,12,12,i==g.slot?3:1);
      if(s.n){
        box(x+1,96,10,4,s.item<8?s.item*32:s.item==10?5:4);
        label(x+2,101,i==g.slot?1:2,"%d",s.n);
      }
    }
    auto s=g.slots[g.slot];label(39,88,2,"%s %d",nameOf(s.item),s.uses);
    if(debugView)label(3,11,4,"%d %d %d  EDITS %d",int(p.x)+g.origin.x,int(p.y)+g.origin.y,int(p.z)+g.origin.z,g.edits);
    if(mapMode){
      float sn=mapMode==1?sinf(p.yaw):0,cs=mapMode==1?cosf(p.yaw):1;
      for(int x=0;x<37;x++)for(int z=0;z<37;z++){
        int a=int(p.x)+lroundf(cs*(x-18)-sn*(z-18));
        int b=int(p.z)+lroundf(sn*(x-18)+cs*(z-18));
        overlay[(10+z)*W+153+x]=topColor(a,b);
      }
      for(auto list:{devices,people})for(int i=0;i<12;i++){
        auto &v=list[i];if(!*v.id)continue;
        Cell cell=local(v.at);
        int a=cell.x-int(p.x),b=cell.z-int(p.z);
        int u=lroundf(a*cs+b*sn),w=lroundf(-a*sn+b*cs);
        if(abs(u)<18&&abs(w)<18)box(170+u,27+w,3,3,v.kind==1?9:v.kind==2?10+v.on:v.kind==3?12+v.on:14);
      }
      box(170,27,3,3,5);
      box(171+lroundf(3*sinf(p.yaw)*(mapMode==2)),28-(mapMode==1?3:lroundf(3*cosf(p.yaw))),1,1,2);
    }
    if(showHelp){
      panel("FIELD GUIDE");
      label(25,28,2,"WASD  SPACE JUMP  F4 FLY");
      label(25,38,2,"HOLD LEFT MINE   RIGHT PLACE");
      label(25,48,2,"E INVENTORY   CLICK TO CRAFT");
      label(25,58,2,"1-9 SELECT   G EAT   M MAP");
      label(25,68,2,"F DEVICE   V MOVE   ESC PAUSE");
      label(25,78,2,"F1 HIDE HELP   F6 BOARDS");
    }
  }
  if(noticeMs>0){box(0,99,W,9,1);label(3,101,4,"%s",notice);}
}
