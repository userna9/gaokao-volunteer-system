"""User-owned AI conversations. Completed turns are committed atomically."""
from __future__ import annotations
import asyncio
import json
import re
import secrets
from contextlib import aclosing
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text
from src.routers.auth import database, session, check_origin, rate_limit, AuthError
from src.routers.ai_advisor import ChatInput, Message, SLOTS, config, sse, stream_answer

router = APIRouter(prefix='/api/ai/conversations', tags=['ai-history'])

class Ask(BaseModel):
    model_config = ConfigDict(extra='forbid')
    message: str = Field(min_length=1, max_length=2000)
    web_search: bool = False
    deep_thinking: bool = False

def key(value):
    if not re.fullmatch(r'[0-9a-f]{32}', value):
        raise HTTPException(404, '对话不存在。')
    return value

def owned(db, user, conversation):
    row = db.execute(text('SELECT id,title,version,created_at,updated_at FROM ai_conversations WHERE id=:id AND user_id=:user'), {'id':key(conversation),'user':user}).mappings().first()
    if not row: raise HTTPException(404, '对话不存在。')
    return row

def format_messages(rows):
    result=[]
    for row in rows:
        sources=row['sources']
        if isinstance(sources,str):
            try: sources=json.loads(sources)
            except ValueError: sources=[]
        item = {'role': row['role'], 'content': row['content'], 'truncated': bool(row['truncated'])}
        if isinstance(sources, dict):
            item['sources'] = sources.get('items', [])
            item['steps'] = sources.get('steps', [])
            if isinstance(sources.get('trace'), list):
                item['trace'] = sources['trace']
        else:
            item['sources'] = sources or []
        result.append(item)
    return result

def read_history(user, conversation):
    with database() as db:
        row=owned(db,user,conversation)
        rows=db.execute(text('SELECT role,content,sources,truncated FROM ai_messages WHERE conversation_id=:id ORDER BY id'),{'id':conversation}).mappings().all()
        return dict(row),format_messages(rows)

def save_turn(user, conversation, version, question, answer, sources, truncated, steps=None, trace=None):
    stored_sources = {'items': sources, 'steps': steps or [], 'trace': trace or []} if steps or trace else sources
    with database() as db:
        changed=db.execute(text('UPDATE ai_conversations SET title=CASE WHEN version=0 THEN :title ELSE title END,version=version+1,updated_at=UTC_TIMESTAMP(6) WHERE id=:id AND user_id=:user AND version=:version'),{'title':question[:80], 'id':conversation,'user':user,'version':version})
        if changed.rowcount != 1: raise HTTPException(409,'对话已被修改或删除，请刷新后重试。')
        for role,content,source,cut in [('user',question,None,False),('assistant',answer,json.dumps(stored_sources,ensure_ascii=False),truncated)]:
            db.execute(text('INSERT INTO ai_messages(conversation_id,role,content,sources,truncated) VALUES (:id,:role,:content,:sources,:cut)'),{'id':conversation,'role':role,'content':content,'sources':source,'cut':cut})

@router.get('')
def conversations(request: Request):
    current=session(request)
    with database() as db:
        rows=db.execute(text('SELECT id,title,created_at,updated_at FROM ai_conversations WHERE user_id=:user ORDER BY updated_at DESC,id DESC LIMIT 100'),{'user':current['user_id']}).mappings().all()
        return {'items':[{'id':r['id'],'title':r['title'],'updated_at':r['updated_at'].isoformat()+'Z'} for r in rows]}

@router.post('')
def create(request: Request):
    check_origin(request);current=session(request,csrf=True)
    identity=secrets.token_hex(16)
    with database() as db:
        db.execute(text('INSERT INTO ai_conversations(id,user_id,title) VALUES (:id,:user,:title)'),{'id':identity,'user':current['user_id'],'title':'新对话'})
    return {'id':identity}

@router.get('/{conversation}')
def detail(conversation: str, request: Request):
    current=session(request);row,messages=read_history(current['user_id'],conversation)
    return {'id':row['id'],'title':row['title'],'messages':messages}

@router.delete('/{conversation}', status_code=204)
def delete(conversation: str, request: Request):
    from fastapi import Response
    check_origin(request);current=session(request,csrf=True)
    with database() as db:
        owned(db,current['user_id'],conversation)
        db.execute(text('DELETE FROM ai_conversations WHERE id=:id AND user_id=:user'),{'id':conversation,'user':current['user_id']})
    return Response(status_code=204)

@router.post('/{conversation}/stream')
def chat(conversation: str, body: Ask, request: Request):
    check_origin(request);current=session(request,csrf=True);config();rate_limit(request,'ai-chat',8,60)
    question=body.message.strip()
    if not question: raise HTTPException(422,'请填写问题。')
    row,history=read_history(current['user_id'],conversation)
    history=history[-8:]
    while history and sum(len(m['content']) for m in history)+len(question)>14000: history=history[2:]
    chat=ChatInput(messages=[Message(role=m['role'],content=m['content']) for m in history]+[Message(role='user',content=question)],
                   web_search=body.web_search, deep_thinking=body.deep_thinking)
    if not SLOTS.acquire(blocking=False): raise HTTPException(429,'当前分析任务较多，请稍后重试。')
    async def generate():
        chunks=[]
        try:
            async with aclosing(stream_answer(chat)) as events:
                async for frame in events:
                    if not frame.startswith('data: '):
                        yield frame;continue
                    event=json.loads(frame[6:])
                    if event['type']=='delta': chunks.append(event['text'])
                    if event['type']=='done':
                        try:
                            await asyncio.to_thread(
                                save_turn, current['user_id'], conversation, row['version'], question,
                                ''.join(chunks), event.get('sources', []), bool(event.get('truncated')),
                                event.get('steps'), event.get('trace'),
                            )
                        except (HTTPException,AuthError):
                            yield sse({'type':'error','message':'回答未能保存，请刷新对话后重试。'});return
                    yield frame
        finally: SLOTS.release()
    return StreamingResponse(generate(),media_type='text/event-stream',headers={'X-Accel-Buffering':'no'})
