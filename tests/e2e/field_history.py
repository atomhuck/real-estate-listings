from roles import *
def main():
 assert PROJECT.startswith('krasnodar-accept-') and scalar("select count(*) from import_batch")=='0'
 owner=login('local-owner',(root/'.local-secrets/bootstrap').read_text());tag=uuid.uuid4().hex[:8];name='Тест истории '+tag
 f={'name_text':name,'price':'1000','address_text':'Учебный адрес','layout_text':'Студия','builder':'Тест'}
 r=act(owner,'/admin/catalog/0/','/admin/catalog/0/',f);assert r.status_code==302;ident=int(r.headers['Location'].rstrip('/').split('/')[-1]);s=session();view='/'+str(ident)+'/';fields=form(s,view);assert post(s,view,fields).status_code==302
 uid=str(uuid.UUID(fields['intent']));lid=scalar("select id from lead where intent='"+uid+"'");assert lid.isdigit()
 page='/admin/leads/'+lid+'/';r=get(owner,page);assert r.status_code==200
 edit={k:fields[k] for k in ['name','lastname','middle_name','phone_number','from_email','comment_text']};edit['comment_text']='Проверено оператором'
 end=time.monotonic()+15
 while scalar('select status from notification_outbox where lead_id='+lid)=='PROCESSING' and time.monotonic()<end:time.sleep(.2)
 assert act(owner,page,page,edit).status_code==302
 admin='/admin/catalog/'+str(ident)+'/';assert act(owner,admin,admin+'delete',{}).status_code==302
 assert scalar("select (building_id is null and building_snapshot='"+name+"' and source='BUILDING')::int from lead where id="+lid)=='1'
 assert scalar("select count(*) from audit where action='UPDATE_LEAD' and entity_id="+lid)=='1'
 data=get(session(),'/api/v1/messages',MAIL).json().get('messages',[])
 mids=[m.get('MessageID','').strip('<>') for m in data]
 ok=[str(x).split('@')[0] for x in mids if str(x).endswith('@estate.invalid')]
 assert ok,'stable application SMTP IDs missing from trap'
 for id in ok:assert scalar("select count(*) from notification_outbox where message_id='"+str(uuid.UUID(id))+"'")=='1'
 out={'source_snapshot_survives_building_delete':True,'audited_lead_edit':True,'observed_stable_message_ids':len(ok)};(REPORT_DIR/('field-history-'+PROFILE+'.json')).write_text(json.dumps(out,indent=2));print(json.dumps(out))
if __name__=='__main__':main()
