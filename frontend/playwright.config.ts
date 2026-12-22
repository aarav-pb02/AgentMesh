import {defineConfig} from '@playwright/test'
import {randomBytes} from 'node:crypto'
import {mkdtempSync} from 'node:fs'
import {tmpdir} from 'node:os'
import {join} from 'node:path'

const port=Number(process.env.AGENTMESH_E2E_PORT ?? 8765)
const token=process.env.AGENTMESH_E2E_TOKEN ??= randomBytes(32).toString('hex')
const python=process.env.AGENTMESH_TEST_PYTHON ?? 'python'
const database=join(mkdtempSync(join(tmpdir(),'agentmesh-e2e-')),'agentmesh.sqlite3')
export default defineConfig({
  testDir:'./e2e',
  workers:1,
  use:{
    baseURL:'http://127.0.0.1:'+port,
    channel:process.env.AGENTMESH_BROWSER_CHANNEL,
    viewport:{width:1440,height:1000},
    trace:'retain-on-failure',
  },
  webServer:{
    command:'"'+python+'" -m server --port '+port+' --database "'+database+'" --suspect-after 1 --offline-after 3',
    cwd:'..',
    env:{AGENTMESH_TOKEN:token,PYTHONDONTWRITEBYTECODE:'1'},
    url:'http://127.0.0.1:'+port+'/health',
    reuseExistingServer:false,
  },
})
