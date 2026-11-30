from choirfolio.flow import run_search,sample_run
from choirfolio.score_library.service import snapshot
from choirfolio.settings import case_records,source_records
from choirfolio.voice_coverage.rules import choose_key,key_label

AS_OF='2026-11-29T11:00:00+08:00'


def make_row(key,floor,ceiling,minutes=20,limit=None,rekey=None,revision=1,
             published='2026-11-20T08:00:00+08:00',**extra):
    facts={'genre':['民谣'],'parts':['S','A'],'floor':floor,'ceiling':ceiling,'minutes':minutes,
           'license':'公开','unison':0.3,'language':'中文'}
    if limit is not None:
        facts['transpose_limit']=limit
    if rekey is not None:
        facts['rekey_minutes']=rekey
    row={'id':key,'revision':revision,'published_at':published,'effective_from':published,
         'effective_to':None,'status':'live','title':f'曲目{key}','index_text':'民谣 合唱',
         'group':'测试组','facts':facts}
    row.update(extra)
    return row


def make_request(low=55,high=75,budget=40,as_of=AS_OF,**criteria):
    profile={'style':['民谣'],'voices':['S','A'],'low':low,'high':high,'budget':budget,'license':'公开'}
    profile.update(criteria)
    return {'text':'民谣','as_of':as_of,'top_k':5,'criteria':profile}


def admitted_evidence(feed,request,key):
    chain=run_search(request,feed)
    admitted={item.key:item for item in chain.eligibility.admitted}
    return admitted[key].evidence


def test_every_admitted_piece_marks_exactly_one_key():
    for entry in case_records():
        chain=sample_run(entry['key'])
        assert chain.eligibility.admitted or entry['key']=='exception'
        for item in chain.eligibility.admitted:
            evidence=item.evidence
            assert evidence['key_label'] in ('原调','升1个半音','升2个半音','降1个半音','降2个半音')
            assert evidence['shifted_floor']==evidence['floor_note']+evidence['key_shift']
            assert evidence['shifted_ceiling']==evidence['ceiling_note']+evidence['key_shift']
            profile=chain.request.ensemble_profile
            assert profile['low']<=evidence['shifted_floor']
            assert evidence['shifted_ceiling']<=profile['high']
            assert evidence['effective_minutes']<=profile['budget']
            assert abs(evidence['key_shift'])<=evidence['transpose_limit']
            assert evidence['effective_minutes']==evidence['rehearsal_minutes']+evidence['rekey_extra_minutes']


def test_sample_ledger_marks_expected_keys():
    receipt=sample_run('primary').receipt()
    marked={row['id']:row['evidence'] for row in receipt['results']}
    assert marked['H-3']['key_label']=='原调'
    assert marked['H-7']['key_label']=='原调'
    assert marked['H-10']['key_label']=='降1个半音'
    assert marked['H-10']['key_margin']==5
    assert marked['H-10']['effective_minutes']==20
    assert marked['H-21']['key_label']=='降1个半音'
    assert marked['H-21']['effective_minutes']==23


def test_transposition_gives_tightest_part_headroom():
    feed=[make_row('T-1',58,74,limit=2,rekey=1)]
    evidence=admitted_evidence(feed,make_request(),'T-1')
    assert evidence['key_shift']==-1
    assert evidence['key_label']=='降1个半音'
    assert (evidence['shifted_floor'],evidence['shifted_ceiling'])==(57,73)
    assert evidence['key_margin']==2>evidence['range_margin']==1


def test_shared_shift_and_out_of_range_key_eliminated():
    feed=[make_row('T-2',58,74,limit=2,rekey=1)]
    evidence=admitted_evidence(feed,make_request(),'T-2')
    assert {'shift':2,'reason':'音域超出团员范围'} in evidence['eliminated_keys']
    assert all(abs(item['shift'])<=evidence['transpose_limit'] for item in evidence['eliminated_keys'])


def test_revision_change_voids_previous_license():
    old=make_row('T-3',58,74,limit=2,rekey=1,published='2026-11-20T08:00:00+08:00')
    new=make_row('T-3',58,74,revision=2,published='2026-11-28T08:00:00+08:00')
    feed=[old,new]
    before=admitted_evidence(feed,make_request(as_of='2026-11-27T08:00:00+08:00'),'T-3')
    assert before['key_shift']==-1
    after=admitted_evidence(feed,make_request(as_of=AS_OF),'T-3')
    assert after['key_shift']==0
    assert after['key_label']=='原调'
    assert after['transpose_limit']==0


def test_unauthorized_transposition_is_never_recommended():
    feed=[make_row('T-4',61,73,limit=1,rekey=1)]
    evidence=admitted_evidence(feed,make_request(),'T-4')
    assert evidence['key_shift']==-1
    assert abs(evidence['key_shift'])<=1
    assert evidence['key_margin']==3


def test_overtime_keys_eliminated_and_extra_minutes_counted():
    feed=[make_row('T-5',60,74,minutes=30,limit=3,rekey=3)]
    chain=run_search(make_request(budget=34),feed)
    (item,)=chain.eligibility.admitted
    evidence=item.evidence
    assert {'shift':-2,'reason':'排练时长超限'} in evidence['eliminated_keys']
    assert {'shift':-3,'reason':'排练时长超限'} in evidence['eliminated_keys']
    assert evidence['key_shift']==-1
    assert evidence['rekey_extra_minutes']==3
    assert evidence['effective_minutes']==33
    plan=chain.selection.additional['rehearsal_plan']
    assert plan[0]['minutes']==33
    assert chain.selection.additional['unused_minutes']==1


def test_original_key_preferred_on_margin_tie():
    feed=[make_row('T-6',57,74,limit=2,rekey=1)]
    evidence=admitted_evidence(feed,make_request(),'T-6')
    assert evidence['key_shift']==0
    assert evidence['rekey_extra_minutes']==0


def test_transposition_fields_are_validated():
    moment=run_search(make_request(),[]).request.as_of
    bad_limit=make_row('T-7',58,74,limit=-1)
    bad_rekey=make_row('T-8',58,74,limit=1,rekey='3')
    report=snapshot([bad_limit,bad_rekey],moment)
    assert {item.key for item in report.isolated}=={'T-7','T-8'}
    assert all(item.reason=='业务字段缺失或类型异常' for item in report.isolated)
    excessive=make_row('T-9',58,74,limit=13)
    assert snapshot([excessive],moment).isolated[0].reason=='移调许可超出 12 半音'


def test_rejected_piece_carries_no_key_marking():
    feed=[make_row('T-10',50,80,limit=2,rekey=1)]
    chain=run_search(make_request(),feed)
    (item,)=chain.eligibility.rejected
    assert '音域超出团员范围' in item.reasons
    assert 'key_label' not in item.evidence


def test_key_label_wording():
    assert key_label(0)=='原调'
    assert key_label(2)=='升2个半音'
    assert key_label(-3)=='降3个半音'


def test_choose_key_without_license_keeps_original():
    evidence=choose_key({'floor':58,'ceiling':74,'minutes':20},{'low':55,'high':75,'budget':40})
    assert evidence['key_shift']==0
    assert evidence['transpose_limit']==0
    assert evidence['eliminated_keys']==[]
