import {expect,test} from '@playwright/test'
import {readFile} from 'node:fs/promises'

test('demo shows a real quota handoff and persists across reload',async({page})=>{
 const errors:string[]=[]
 page.on('pageerror',error=>errors.push(error.message))
 await page.goto('/')
 await expect(page.getByRole('heading',{name:/Keep your AI/})).toBeVisible()
 await page.getByRole('button',{name:'Launch demo'}).click()
 await page.getByLabel('Server deployment token').fill(process.env.AGENTMESH_E2E_TOKEN!)
 await page.getByRole('dialog').getByRole('button',{name:'Launch demo'}).click()
 await expect(page.getByRole('heading',{name:'Command center'})).toBeVisible()
 await expect(page.getByText('Live connection',{exact:true})).toBeVisible()
 await page.getByRole('button',{name:'Start project'}).click()
 await page.getByRole('button',{name:'Exhaust Atlas quota'}).click()
 await page.getByRole('button',{name:/Recovery center/}).click()
 await expect(page.getByText('Implement the task API',{exact:true}).first()).toBeVisible()
 await expect(page.getByText('Task reassigned').first()).toBeVisible()
 await expect(page.getByText(/Atlas → Relay/)).toBeVisible()
 await page.reload()
 await expect(page.getByRole('heading',{name:'Command center'})).toBeVisible()
 await expect(page.getByRole('button',{name:/Atlas Backend.*Quota exhausted/})).toBeVisible()
 if(process.env.AGENTMESH_E2E_SCREENSHOT)await page.screenshot({path:process.env.AGENTMESH_E2E_SCREENSHOT,fullPage:true})
 await page.getByRole('button',{name:'Finish active tasks'}).click()
 await expect(page.getByText('4 / 4',{exact:true})).toBeVisible()
 expect(errors).toEqual([])
})

test('mobile landing and join validation',async({page})=>{
 await page.setViewportSize({width:390,height:844})
 await page.goto('/')
 await expect(page.getByRole('button',{name:'Create project'})).toBeVisible()
 await expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBe(390)
 await page.getByRole('button',{name:'Join a project'}).click()
 await page.getByLabel('Display name').fill('Tester')
 await page.getByLabel('Project ID').fill('11111111-1111-4111-8111-111111111111')
 await page.getByLabel('Invitation key').fill('invalid-invitation-key-123')
 await page.getByRole('dialog').getByRole('button',{name:'Join project'}).click()
 await expect(page.getByRole('alert')).toHaveText('Project or invitation is invalid.')
})

test('renewed participant access file opens the existing project',async({page,request})=>{
 const response=await request.post('/api/v1/projects',{data:{
   name:'Access file fixture',prompt:'Verify a private access file',demo:false,
   deployment_key:process.env.AGENTMESH_E2E_TOKEN!,
 }})
 expect(response.status()).toBe(201)
 const credentials=await response.json()
 await page.goto('/')
 await page.getByRole('button',{name:'Open saved project'}).click()
 await page.getByLabel('Import private access file').setInputFiles({
   name:'participant.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify(credentials)),
 })
 await expect(page.getByRole('heading',{name:'Command center'})).toBeVisible()
 await expect(page.getByText('Live connection',{exact:true})).toBeVisible()
})

test('network recovery and connection wizard use live server state',async({page})=>{
 await page.goto('/')
 await page.getByRole('button',{name:'Launch demo'}).click()
 await page.getByLabel('Server deployment token').fill(process.env.AGENTMESH_E2E_TOKEN!)
 await page.getByRole('dialog').getByRole('button',{name:'Launch demo'}).click()
 await page.getByRole('button',{name:'Start project'}).click()
 await page.getByRole('button',{name:'Disconnect Nova'}).click()
 await expect(page.getByRole('button',{name:/Nova Frontend.*Unresponsive/})).toBeVisible()
 await expect(page.getByRole('button',{name:/Nova Frontend.*Offline/})).toBeVisible({timeout:8000})
 await page.getByRole('button',{name:/Recovery center/}).click()
 await expect(page.getByText(/Assignment lease expired/).first()).toBeVisible()
 await page.getByRole('navigation').getByRole('button',{name:'Connections'}).click()
 await expect(page.getByText(/Database ready/)).toBeVisible({timeout:10000})
 await expect(page.getByRole('heading',{name:'Connect a worker'})).toBeVisible()
 await page.getByLabel('Worker name').fill('Backend Codex')
 await page.getByRole('button',{name:'Add worker to device'}).click()
 await page.getByLabel('Provider',{exact:true}).selectOption('claude')
 await page.getByLabel('Worker name').fill('Frontend Claude')
 await page.getByRole('button',{name:'Add worker to device'}).click()
 const downloaded=page.waitForEvent('download')
 await page.getByRole('button',{name:'Download device profile'}).click()
 const download=await downloaded
 expect(download.suggestedFilename()).toBe('device.json')
 const profile=JSON.parse(await readFile(await download.path(),'utf8'))
 expect(profile.agents.map((agent:{mode:string})=>agent.mode)).toEqual(['codex','claude'])
 expect(new Set(profile.agents.map((agent:{id:string})=>agent.id)).size).toBe(2)
})
