const {chromium}=require('playwright');const {spawn}=require('child_process');
(async()=>{
 const b=await chromium.launch({args:['--use-angle=swiftshader','--enable-unsafe-swiftshader','--allow-file-access-from-files']});
 const pg=await b.newPage({viewport:{width:540,height:960},deviceScaleFactor:2});
 await pg.goto('file://'+__dirname+'/uyku_apnesi.html');await pg.waitForFunction('window.ready===true');
 const FPS=30,DUR=await pg.evaluate('window.DUR'),N=FPS*DUR,out=process.argv[2];
 const ff=spawn('ffmpeg',['-y','-loglevel','error','-f','image2pipe','-framerate',''+FPS,'-i','-','-f','lavfi','-i','anullsrc=r=44100:cl=stereo','-shortest','-c:v','libx264','-preset','veryfast','-crf','20','-pix_fmt','yuv420p','-r',''+FPS,'-c:a','aac','-movflags','+faststart',out]);
 ff.stderr.on('data',d=>process.stderr.write(d));
 for(let i=0;i<N;i++){await pg.evaluate(t=>window.renderAt(t),i/FPS);const buf=await pg.screenshot({type:'jpeg',quality:92});
   if(!ff.stdin.write(buf)) await new Promise(r=>ff.stdin.once('drain',r)); if(i%150==0)console.log(i,'/',N);}
 ff.stdin.end();await new Promise(r=>ff.on('close',r));await b.close();})();
