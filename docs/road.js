// The schematic preserves hop order. Positions are spaced for legibility.
function routeScene(canvas) {
  const ctx = canvas.getContext("2d");
  const sea = "#56f6ea";
  const amber = "#ffbe55";
  const sky = "#061730";
  let route, width, height, lane, nodes, backdrop;
  let elapsed = 0;
  let playing = !matchMedia("(prefers-reduced-motion: reduce)").matches;
  let lastFrame, frame;

  function box(x, y, w, h, color, radius = 0) {
    ctx.fillStyle = color;
    ctx.beginPath();
    ctx.roundRect(x, y, w, h, radius);
    ctx.fill();
  }
  function circle(x, y, r, color) {
    ctx.fillStyle = color;
    ctx.beginPath();
    ctx.arc(x, y, r, 0, 2 * Math.PI);
    ctx.fill();
  }
  function line(points, color, thickness = 1) {
    ctx.strokeStyle = color;
    ctx.lineWidth = thickness;
    ctx.beginPath();
    points.forEach(([x,y]) => ctx.lineTo(x,y));
    ctx.stroke();
  }
  function tag(x, y, text, color, size) {
    ctx.font = "600 " + size + "px Consolas, monospace";
    ctx.textAlign = "center";
    ctx.fillStyle = color;
    ctx.fillText(text,x,y);
  }

  function car(x,y,scale,color) {
    ctx.save();
    ctx.translate(x,y);
    ctx.scale(scale,scale);
    box(-24,6,49,7,"#081520",5);
    box(-16,-10,30,15,color,7);
    box(-13,-8,11,8,"#375372",3);
    box(0,-8,11,8,"#213754",3);
    box(-23,-2,47,11,color,4);
    box(-22,0,4,4,"#fc8f77",2);
    box(19,0,5,4,"#fff6b3",2);
    for (const dx of [-13,14]) {
      circle(dx,8,5,"#091523");
      circle(dx,8,2.5,"#9cafc3");
    }
    ctx.restore();
  }
  function aircraft(x,y) {
    ctx.save();
    ctx.translate(x,y);
    for (const s of [-1,1]) {
      line([[s*9,0],[s*28,-6],[s*28,-11]],"#c7dae9",4);
      line([[s*6,3],[s*15,13],[s*21,13]],"#8eaec9",2.4);
      box(s*28-16,-14,32,3,sea,2);
      box(s*28-5,-11,10,7,"#7797b3",3);
    }
    box(-17,-6,34,14,"#e1edff",6);
    box(-8,3,16,11,"#496781",4);
    circle(0,9,5,sea);
    circle(0,9,2.5,"#0c1a2e");
    ctx.restore();
  }
  function city() {
    const gradient = ctx.createLinearGradient(0,0,0,lane);
    gradient.addColorStop(0,sky);
    gradient.addColorStop(.5,"#174577");
    gradient.addColorStop(1,"#fd633c");
    box(0,0,width,lane,gradient);
    for (let i=0; i<100; i++) {
      circle((i*619)%width, 10 + (i*197)%(lane-30), i%4===0 ? 1.2 : .7, "#799bb970");
    }
    const ground = lane-26;
    // A setting sun and a distant ridge sit behind the schematic.
    const sun = width * .78;
    const radius = lane * .23;
    circle(sun,lane*.53,radius+7,"#ff8e362e");
    circle(sun,lane*.53,radius,"#ffac38");
    for (let j=0;j<4;j++) {
      box(sun-radius+6*j,lane*.53+j*8,radius*2+14,2+j,"#ff6842");
    }
    ctx.beginPath();
    ctx.moveTo(0,ground);
    for (let x=0;x<=width+24;x+=24) {
      ctx.lineTo(x,ground-60-16*Math.sin(x*.028)-((x*7)%29));
    }
    ctx.lineTo(width,ground);
    ctx.fillStyle="#14294fa8";
    ctx.fill();
    for (let band=0;band<2;band++) {
      for (let i=0;i<width/36+1;i++) {
        const x=i*36-15*band;
        const h=17+((i*179+band*249)%73)*(band ? .49 : .9);
        box(x,ground-h,34,h,band?"#0b1d3a":"#123259",2);
        box(x+7,ground-h-4,14,5,band?"#0b1d3a":"#123259");
        for (let k=0;k<h-12;k+=9) {
          for (let j=0;j<3;j++) {
            if ((i+j*2+k)%5<2) box(x+6+j*8,ground-h+6+k,4,3,i%4 ? "#56e4fc52" : "#ffb56480");
          }
        }
      }
    }
    box(0,ground,width,4,"#56768d");
    box(0,ground+4,width,65,"#293e55");
    for (let x=4;x<width;x+=34) box(x,lane+12,18,2,"#8fa8b88c");
    box(0,lane+41,width,2,"#547087");
    box(0,lane+43,width,height-lane-43,sky);
    for (let x=80;x<width;x+=181) car(x,lane+24,.65,"#51677f");
  }
  function bezier(i,t) {
    const a=nodes[i], b=nodes[i+1];
    const lift = a.y===b.y ? (width<700?30:46) : 47;
    return [a.x+(b.x-a.x)*t, a.y+(b.y-a.y)*t-4*t*(1-t)*lift];
  }

  function layout() {
    if (!route) return;
    const compact = canvas.clientWidth<650;
    width=compact?590:1120;
    height=width*canvas.clientHeight/canvas.clientWidth;
    lane=height-75;
    const ratio=Math.max(1,window.devicePixelRatio*canvas.clientWidth/width);
    canvas.width=Math.round(width*ratio);
    canvas.height=Math.round(height*ratio);
    ctx.setTransform(ratio,0,0,ratio,0,0);
    city();
    const gap=compact?36:64;
    const airX=width*(route.nodes.length > 9 ? .2 : .27);
    const first=airX+(compact?34:57);
    nodes=route.nodes.map((name,i)=>{
      if(i===0) return {x:gap,y:lane};
      if(i===1) return {x:airX,y:60};
      return {x:first+(width-gap-first)*(i-2)/(route.nodes.length-3),y:lane};
    });
    route.links.forEach((tech,i)=>{
      const color=tech==="RF"?amber:sea;
      ctx.setLineDash(tech==="RF"?[7,5]:[]);
      const points=Array.from({length:41},(_,k)=>bezier(i,k/40));
      line(points,color+"22",8);
      line(points,color,2.3);
      ctx.setLineDash([]);
      if (i===0 || i===1) {
        const [x,y]=bezier(i,.48);
        tag(x+(i===0?-19:20),y-4,tech,color,14);
      }
    });
    nodes.forEach(({x,y},i)=>{
      if (i===1) {
        aircraft(x,y);
        tag(x,y-25,"U2","#defff7",18);
      } else {
        const end=i===0 || i===nodes.length-1;
        car(x,y,compact ? .78 : 1.05,end ? sea : "#c6d9ed");
        tag(x,lane+65,route.nodes[i],end ? sea : "#d7e9fa",compact?17:16);
      }
    });
    backdrop=document.createElement("canvas");
    backdrop.width=canvas.width;
    backdrop.height=canvas.height;
    backdrop.getContext("2d").drawImage(canvas,0,0);
    draw();
  }

  function draw() {
    if (!backdrop) return;
    ctx.drawImage(backdrop,0,0,width,height);
    const count=route.links.length;
    for (let n=0;n<3;n++) {
      const phase=((elapsed/5600+n/3)%1)*count;
      const i=Math.floor(phase);
      const [x,y]=bezier(i,phase-i);
      const color=route.links[i]==="RF"?amber:sea;
      circle(x,y,13,color+"24");
      circle(x,y,7,color+"88");
      circle(x,y,4.1,"#ffffff");
    }
  }
  function tick(now) {
    if (lastFrame) elapsed+=Math.min(now-lastFrame,90);
    lastFrame=now;
    draw();
    frame=requestAnimationFrame(tick);
  }
  function play(enabled) {
    playing=enabled;
    cancelAnimationFrame(frame);
    lastFrame=0;
    if (enabled) frame=requestAnimationFrame(tick);
    document.getElementById("animate").textContent=enabled?"Pause motion":"Play motion";
  }
  document.getElementById("animate").onclick=()=>play(!playing);
  new ResizeObserver(layout).observe(canvas);
  play(playing);
  return {set(routeData){route=routeData;elapsed=0;layout();}, seek(ms){play(false);elapsed=ms;draw();}};
}

