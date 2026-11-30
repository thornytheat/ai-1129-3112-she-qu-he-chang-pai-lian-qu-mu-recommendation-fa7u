def screen(score_sheet,request,context):
    public=request['license']=='公开'; supported=request['license'] in ('公开','团内')
    checks=[(bool(context['style_matches']),'曲风不符'),(context['range_margin']>=0,'音域超出团员范围'),
            (not context['missing_voices'],'欠缺必要声部'),(score_sheet['minutes']<=request['budget'],'排练时长超限'),
            (supported and (not public or score_sheet['license']=='公开'),'谱面限内部使用')]
    return [reason for result,reason in checks if not result]


def key_label(shift):
    if shift>0:
        return f'升{shift}个半音'
    if shift<0:
        return f'降{-shift}个半音'
    return '原调'


def choose_key(score_sheet, ensemble_profile):
    """为入选谱面标出一个能开练的调。

    各声部共用同一移调量：谱面音域整体平移后任一端越出全团申报音域，
    该调淘汰；换调多花的分钟（|移调量| × 每半音加时）计入这首的排练用时，
    超时的调淘汰；移调许可只认当前修订的登记值，越权的调不作候选。
    可行调中最吃紧声部余量最大者优先，并列时移调量小者优先（原调已经练过），
    再并列取降调。
    """
    low=ensemble_profile['low']; high=ensemble_profile['high']
    floor=score_sheet['floor']; ceiling=score_sheet['ceiling']
    limit=score_sheet.get('transpose_limit',0)
    rekey=score_sheet.get('rekey_minutes',0)
    budget=ensemble_profile['budget']; minutes=score_sheet['minutes']
    candidates=[]; eliminated=[]
    for shift in range(-limit,limit+1):
        if not low<=floor+shift or not ceiling+shift<=high:
            eliminated.append({'shift':shift,'reason':'音域超出团员范围'})
            continue
        extra=abs(shift)*rekey
        if minutes+extra>budget:
            eliminated.append({'shift':shift,'reason':'排练时长超限'})
            continue
        margin=min(floor+shift-low,high-ceiling-shift)
        candidates.append((shift,extra,margin))
    if not candidates:
        raise ValueError('入选谱面没有可开练的调')
    shift,extra,margin=min(candidates,key=lambda option:(-option[2],abs(option[0]),option[0]))
    return {'key_shift':shift,'key_label':key_label(shift),'shifted_floor':floor+shift,
            'shifted_ceiling':ceiling+shift,'key_margin':margin,'rekey_extra_minutes':extra,
            'effective_minutes':minutes+extra,'transpose_limit':limit,'eliminated_keys':eliminated}


def collection_requirements(score_sheet, ensemble_profile, context):
    return {'extend_lower_by_semitones':max(0,ensemble_profile['low']-score_sheet['floor']),
            'extend_upper_by_semitones':max(0,score_sheet['ceiling']-ensemble_profile['high']),
            'rehearsal_deficit_min':max(0,score_sheet['minutes']-ensemble_profile['budget']),
            'license_available':score_sheet['license']}
