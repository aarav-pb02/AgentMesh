// Original conceptual GIFs using existing Playwright; no application dependency added.
// Run after frontend dependencies exist: node scripts/docs-assets.mjs
import {createRequire} from 'node:module'
import {mkdir,writeFile,readFile} from 'node:fs/promises'
import {resolve,dirname} from 'node:path'
import {fileURLToPath} from 'node:url'
const root=resolve(dirname(fileURLToPath(import.meta.url)),'..')
const require=createRequire(resolve(root,'frontend/package.json'))
const {chromium}=require('@playwright/test')
const browser=await chromium.launch({channel:process.env.AGENTMESH_BROWSER_CHANNEL||'chrome',headless:true})
try{
 const page=await browser.newPage()
 if(process.argv.includes('--mermaid')){
  const parser=process.env.AGENTMESH_MERMAID_JS
  if(!parser)throw new Error('Set AGENTMESH_MERMAID_JS to a local mermaid.min.js for documentation validation.')
  await page.addScriptTag({path:parser})
  const files=['README.md','docs/DIAGRAMS.md']
  let count=0
  for(const file of files){
   const text=await readFile(resolve(root,file),'utf8')
   for(const match of text.matchAll(/```mermaid\s*\n([\s\S]*?)```/g)){
    await page.evaluate(async code=>{mermaid.initialize({startOnLoad:false,securityLevel:'strict'});await mermaid.parse(code)},match[1])
    count++
   }
  }
  console.log(`${count} Mermaid blocks parsed successfully.`)
 }else{
  const colors=['#0b1224','#111e35','#1e3454','#38bdf8','#a78bfa','#34d399','#fbbf24','#f87171','#94a3b8','#f1f5f9','#243c5c','#203048','#34425c','#6285a0','#546180','#1b2542']
  const width=480,height=190
  const target=resolve(root,'docs/assets/animations')
  await mkdir(target,{recursive:true})
  for(const mode of ['network','assignment','recovery','collaboration']){
   const frames=await page.evaluate(({colors,width,height,mode})=>{
    const palette=colors.map(hex=>[1,3,5].map(i=>parseInt(hex.slice(i,i+2),16)))
    const canvas=document.createElement('canvas');canvas.width=width;canvas.height=height
    const c=canvas.getContext('2d',{willReadFrequently:true})
    const frames=[]
    for(let frame=0;frame<16;frame++){
     const t=frame/16
     c.fillStyle=colors[0];c.fillRect(0,0,width,height)
     c.font='bold 15px sans-serif';c.fillStyle=colors[9]
     const titles={network:'PROJECT MESSAGE ROUTING',assignment:'CAPABILITY-BASED ASSIGNMENT',recovery:'FAILURE AND CHECKPOINT HANDOFF',collaboration:'FRONTEND / BACKEND COORDINATION'}
     c.fillText(titles[mode],18,25)
     c.font='10px sans-serif';c.fillStyle=colors[8];c.fillText('CONCEPTUAL ILLUSTRATION / NO LIVE PROVIDER SESSION',18,44)
     const nodes=[[65,108,'FRONTEND'],[240,108,'HOST'],[415,108,'BACKEND']]
     c.lineWidth=2;c.strokeStyle=colors[2];c.beginPath();c.moveTo(65,108);c.lineTo(415,108);c.stroke()
     for(let i=0;i<3;i++){
      const [x,y,name]=nodes[i]
      let col=i===1?4:3
      if(mode==='recovery'&&i===0&&frame>4)col=7
      if(mode==='assignment'&&i===2&&frame>8)col=5
      if(mode==='recovery'&&i===2&&frame>10)col=5
      c.fillStyle=colors[1];c.beginPath();c.arc(x,y,23,0,Math.PI*2);c.fill()
      c.strokeStyle=colors[col];c.lineWidth=3;c.stroke()
      c.fillStyle=colors[col];c.beginPath();c.arc(x,y,6,0,Math.PI*2);c.fill()
      c.font='bold 11px sans-serif';c.fillStyle=colors[9];c.textAlign='center';c.fillText(name,x,153);c.textAlign='left'
     }
     let position=65+t*350
     if(mode==='assignment')position=240+t*175
     if(mode==='recovery')position=frame<5?65:240+Math.max(0,(frame-5)/10)*175
     c.fillStyle=colors[mode==='recovery'&&frame<5?7:5];c.beginPath();c.arc(position,108,5,0,Math.PI*2);c.fill()
     if(mode==='collaboration'){
      c.fillStyle=colors[4];c.beginPath();c.arc(415-t*350,85,4,0,Math.PI*2);c.fill()
     }
     c.font='10px sans-serif';c.fillStyle=colors[8]
     const notes={network:'Authenticated events travel through AgentMesh.',assignment:'Reviewed task > eligible worker > versioned lease.',recovery:'Reported failure > new version > eligible replacement.',collaboration:'Providers receive queued messages at assignment boundaries.'}
     c.fillText(notes[mode],18,177)
     const data=c.getImageData(0,0,width,height).data
     const indexed=[]
     for(let i=0;i<data.length;i+=4){
      let best=0,distance=Infinity
      for(let p=0;p<palette.length;p++){
       const d=(data[i]-palette[p][0])**2+(data[i+1]-palette[p][1])**2+(data[i+2]-palette[p][2])**2
       if(d<distance){distance=d;best=p}
      }
      indexed.push(best)
     }
     frames.push(indexed)
    }
    return frames
   },{colors,width,height,mode})
   // GIF LZW resets in small blocks: dictionary always fits nine-bit codes.
   // This compresses repeated vector pixels without a GIF library or runtime package.
   function compress(pixels){
    const codes=[]
    for(let start=0;start<pixels.length;start+=200){
     codes.push(256)
     const end=Math.min(start+200,pixels.length),dict=new Map();let next=258
     let prefix=pixels[start],key=String(prefix)
     for(let i=start+1;i<end;i++){
      const symbol=pixels[i],joined=key+','+symbol
      if(dict.has(joined)){prefix=dict.get(joined);key=joined}
      else{codes.push(prefix);dict.set(joined,next++);prefix=symbol;key=String(symbol)}
     }
     codes.push(prefix)
    }
    codes.push(257)
    const packed=[];let accumulator=0,bits=0
    for(const code of codes){accumulator|=code<<bits;bits+=9;while(bits>=8){packed.push(accumulator&255);accumulator>>>=8;bits-=8}}
    if(bits)packed.push(accumulator&255)
    return packed
   }
   const bytes=[...Buffer.from('GIF89a'),width&255,width>>8,height&255,height>>8,0xf7,0,0]
   for(let i=0;i<256;i++)bytes.push(...(i<colors.length?[1,3,5].map(x=>parseInt(colors[i].slice(x,x+2),16)):[0,0,0]))
   bytes.push(0x21,0xff,11,...Buffer.from('NETSCAPE2.0'),3,1,0,0,0)
   for(const frame of frames){
    bytes.push(0x21,0xf9,4,4,12,0,0,0,0x2c,0,0,0,0,width&255,width>>8,height&255,height>>8,0,8)
    const data=compress(frame)
    for(let i=0;i<data.length;i+=255){const block=data.slice(i,i+255);bytes.push(block.length,...block)}
    bytes.push(0)
   }
   bytes.push(0x3b)
   const file=resolve(target,mode+'.gif');await writeFile(file,Buffer.from(bytes))
   console.log(`${mode}.gif: ${bytes.length} bytes, 16 conceptual frames`)
   await page.setContent('<img alt="GIF decoder verification" id="gif">')
   await page.locator('#gif').evaluate(async(img,data)=>{img.src='data:image/gif;base64,'+data;await img.decode();if(img.naturalWidth!==480)throw new Error('Invalid GIF')},Buffer.from(bytes).toString('base64'))
  }
 }
}finally{await browser.close()}
