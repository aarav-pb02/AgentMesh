import assert from 'node:assert/strict'
import {describe,it} from 'node:test'
import {mergeEvents, needsRecovery, percent, recoverableWorkers, type Agent, type Event, type Task} from './model.ts'

const event=(seq:number,type:string):Event=>({id:String(seq),seq,type,at:123,text:'Event'})
describe('Dashboard project data',()=>{
 it('deduplicates replayed events and preserves server order',()=>{
  assert.deepEqual(mergeEvents([event(2,'task.assigned')],[event(1,'project.created'),event(2,'task.assigned')]).map(item=>item.seq),[1,2])
 })
 it('highlights recovery without classifying ordinary messages as failures',()=>{
  assert.equal(needsRecovery(event(1,'task.reassigned')),true)
  assert.equal(needsRecovery(event(2,'message')),false)
 })
 it('only suggests idle workers with suitable skills, remaining budget and no previous attempt',()=>{
  const task={capabilities:['backend'],tried:['atlas']} as Task
  const agent=(id:string,capabilities:string[],requests=0,status='idle')=>({id,status,capabilities,requests,budget:1} as Agent)
  assert.deepEqual(recoverableWorkers(task,[agent('atlas',['backend']),agent('nova',['frontend']),agent('iris',['backend'],1),
    agent('pulse',['backend'],0,'working'),agent('relay',['backend'])]).map(item=>item.id),['relay'])
 })
 it('counts completed tasks without inflating progress from pending or failed work',()=>{
  assert.equal(percent([]),0)
  assert.equal(percent([{status:'completed'},{status:'failed'},{status:'pending'}] as Task[]),33)
 })
})
