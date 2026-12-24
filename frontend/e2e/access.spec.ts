import {expect,test} from '@playwright/test'
import {readFile} from 'node:fs/promises'

test('participant downloads only its current validated connector key',async({page,request})=>{
 const created=await request.post('/api/v1/projects',{data:{
  name:'Participant access',prompt:'Test exact participant identity',deployment_key:process.env.AGENTMESH_E2E_TOKEN!,
 }})
 const host=await created.json()
 const joined=await request.post('/api/v1/projects/'+host.project_id+'/join',{data:{participant:'Desktop',invite:host.invite}})
 const member=await joined.json()
 await page.addInitScript(session=>sessionStorage.setItem('agentmesh.session',JSON.stringify(session)),member)
 await page.goto('/')
 await page.getByRole('navigation').getByRole('button',{name:'Connections'}).click()
 const downloading=page.waitForEvent('download')
 await page.getByRole('button',{name:'Download participant access file'}).click()
 const file=await downloading
 const access=JSON.parse(await readFile(await file.path(),'utf8'))
 expect(access.key===member.key).toBe(true)
 expect(access.key===host.key).toBe(false)
 expect(access.participant_id).toBe(member.participant_id)
 const revoked=await request.post('/api/v1/projects/'+host.project_id+'/participants/'+member.participant_id+'/revoke',{
  headers:{Authorization:'Bearer '+host.key},data:{},
 })
 expect(revoked.status()).toBe(200)
 await expect(page.getByRole('button',{name:'Return home'})).toBeVisible()
 await expect(page.getByRole('button',{name:'Download participant access file'})).toHaveCount(0)
})
