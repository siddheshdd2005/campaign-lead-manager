import copy
from datetime import timedelta

import pytest
from sqlalchemy import select

from backend.app.catalogue import CATALOGUE
from backend.app.config import settings
from backend.app.db import SessionLocal, now
from backend.app.models import Campaign, Conversation, Customer, ImportBatch, Message, Recipient, TemplateBinding
from backend.app.template_refresh import campaign_readiness
from backend.app.whatsapp import WhatsApp, validate_template
from backend.app.worker import prepare_opening
from backend.tests.test_application import choose

BODY = 'Hi Customer,\nYour MoneyFriend - Home Loan details are available to view.\nClick below to check.'


def utility_record():
    return {'name':'utility_home_loan','status':'APPROVED','language':'en','category':'UTILITY','components':[
        {'type':'BODY','text':BODY},
        {'type':'BUTTONS','buttons':[{'type':'QUICK_REPLY','text':'Check Now'},{'type':'QUICK_REPLY','text':'Stop'}]},
    ]}


def make_campaign(db, key='utility_home_loan', lang='en', stale=False):
    content=CATALOGUE['campaigns'][key]['languages'][lang]
    customer=Customer(phone='+919876543210',language=lang)
    batch=ImportBatch(filename='utility-test.xlsx',path='',status='ready',user_id='test-admin')
    db.add_all([customer,batch]); db.flush()
    binding=TemplateBinding(campaign_key=key,language=lang,template_name=content['template_name'],
        meta_language=content['meta_language'],status='APPROVED',match_error='',media_id='',
        checked_at=now()-timedelta(hours=2) if stale else now())
    db.add(binding)
    campaign=Campaign(user_id='test-admin',batch_id=batch.id,launch_key='utility-test',title='Home Loan',
        campaign_key=key,mode='live',snapshot={**copy.deepcopy(CATALOGUE),'bindings':{lang:{
            'template_name':binding.template_name,'meta_language':binding.meta_language,'media_id':'',
        }}})
    db.add(campaign);db.flush()
    recipient=Recipient(campaign_id=campaign.id,customer_id=customer.id,language=lang)
    db.add(recipient);db.flush()
    return campaign,recipient,binding


def test_only_separate_utility_home_loan_english_is_utility():
    for key,campaign in CATALOGUE['campaigns'].items():
        for lang,content in campaign['languages'].items():
            if campaign.get('utility'):
                assert content['category']=='UTILITY' and content['header_format']=='NONE'
                if key!='utility_home_loan':
                    continue
                assert content['template_name']=='utility_home_loan'
                assert content['category']=='UTILITY'
                assert content['header_format']=='NONE'
                assert content['footer']=='' and content['body']==BODY
                assert content['options']==[{'label':'Check Now','next':'home.purpose'},{'label':'Stop','next':'stop'}]
            else:
                assert content.get('category','MARKETING')=='MARKETING'
                assert content.get('header_format','IMAGE')=='IMAGE'
                assert len(content['options'])==3


@pytest.mark.parametrize('problem',['none','category','header','body','footer','buttons'])
def test_exact_utility_contract(problem):
    record=utility_record()
    if problem=='category': record['category']='MARKETING'
    elif problem=='header': record['components'].append({'type':'HEADER','format':'IMAGE'})
    elif problem=='body': record['components'][0]['text']+=' changed'
    elif problem=='footer': record['components'].append({'type':'FOOTER','text':'unexpected footer'})
    elif problem=='buttons': record['components'][1]['buttons'].reverse()
    result=validate_template(record,CATALOGUE['campaigns']['utility_home_loan']['languages']['en'])
    assert (result=='') == (problem=='none')


@pytest.mark.parametrize('key,lang',[(key,lang) for key,c in CATALOGUE['campaigns'].items()
    for lang in c['languages'] if not c.get('utility')])
def test_other_openings_still_reject_utility_category(key,lang):
    assert validate_template(utility_record(),CATALOGUE['campaigns'][key]['languages'][lang])=='Template category differs from Marketing.'


@pytest.mark.parametrize('index,target',[(0,'home.purpose'),(1,'stop')])
def test_utility_wire_and_followup_mapping(monkeypatch,index,target):
    monkeypatch.setattr(settings,'whatsapp_send_enabled',True)
    monkeypatch.setattr(WhatsApp,'send',lambda *a,**k:pytest.fail('No real send during tests'))
    with SessionLocal() as db:
        campaign,recipient,binding=make_campaign(db)
        prepare_opening(db,recipient.id)
        message=db.scalar(select(Message).where(Message.recipient_id==recipient.id))
        wire=message.payload['wire']
        assert wire['type']=='template'
        assert wire['template']['name']=='utility_home_loan'
        assert wire['template']['language']=={'code':'en'}
        assert [c['type'] for c in wire['template']['components']]==['button','button']
        assert [c['index'] for c in wire['template']['components']]==['0','1']
        assert not message.payload['image'] and message.payload['footer']==''
        conversation=db.get(Conversation,message.conversation_id)
        choose(db,conversation,index)
        assert conversation.node==target
        if index==1: assert db.get(Customer,recipient.customer_id).suppressed


def test_utility_auto_refresh_does_not_require_media(monkeypatch):
    monkeypatch.setattr(settings,'whatsapp_send_enabled',True)
    monkeypatch.setattr(WhatsApp,'templates',lambda self:[utility_record()])
    with SessionLocal() as db:
        campaign,recipient,binding=make_campaign(db,stale=True)
        assert campaign_readiness(db,campaign,'en')==''
        assert binding.status=='APPROVED' and not binding.match_error and not binding.media_id


def test_utility_simulator_has_no_image_or_extra_button(client):
    result=client.post('/api/test-lab',json={'campaign_key':'utility_home_loan','language':'en'})
    assert result.status_code==200
    with SessionLocal() as db:
        message=db.scalar(select(Message).where(Message.body==BODY))
        assert message.state=='simulated' and not message.payload['image']
        assert [o['label'] for o in message.payload['options']]==['Check Now','Stop']
