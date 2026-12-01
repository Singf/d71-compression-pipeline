from lesson_io import read,pair_paths

# [1] 필수 조건: 하나라도 없으면 같은 조건에서 쟀는지 알 수 없으므로 비교를 거부한다.
REQUIRED_CONDITIONS=('mode','question_hash','questions','levels','output_tokens')
# [2] fp는 모델마다 다른 식별값이라 달라도 된다. 나머지 조건은 모두 같아야 한다.
MODEL_SPECIFIC=frozenset({'fp'})


def _check_conditions(base,candidate,reasons):
    """측정 조건이 비교 가능한지 검사하고, 문제를 reasons에 덧붙인다."""
    bc,cc=base.get('conditions'),candidate.get('conditions')
    if not isinstance(bc,dict) or not isinstance(cc,dict):
        reasons.append('conditions가 없거나 사전이 아님')
        return
    # [3] 누락을 기본값으로 채우지 않는다. 빠졌다는 사실 자체를 이유로 남긴다.
    for side,cond in (('base',bc),('candidate',cc)):
        missing=[k for k in REQUIRED_CONDITIONS if k not in cond]
        if missing:
            reasons.append(f'{side} 필수 조건 누락: {missing}')
    # [4] 교집합이 아니라 합집합으로 본다. 한쪽에만 있는 조건(예: runtime)도 차이로 잡는다.
    for key in sorted((bc.keys()|cc.keys())-MODEL_SPECIFIC):
        if key in bc and key in cc:
            if bc[key]!=cc[key]:
                reasons.append(f'조건 불일치: {key} ({bc[key]!r} != {cc[key]!r})')
        elif key not in REQUIRED_CONDITIONS:   # 필수 항목 누락은 [3]에서 이미 보고함
            reasons.append(f'한쪽에만 있는 조건: {key}')


def _check_correct(base,candidate,reasons):
    """correct 사전의 형식·문항 ID·문항 수를 검사한다."""
    bc,cc=base.get('correct'),candidate.get('correct')
    valid=True
    for side,result,cond in (('base',bc,base.get('conditions')),
                             ('candidate',cc,candidate.get('conditions'))):
        if not isinstance(result,dict) or not result:
            reasons.append(f'{side} correct가 비어 있거나 사전이 아님')
            valid=False
            continue
        # [5] 'False' 같은 문자열은 파이썬에서 참이므로 정답으로 잘못 세어진다. bool만 허용한다.
        not_bool=[q for q,v in result.items() if not isinstance(v,bool)]
        if not_bool:
            reasons.append(f'{side} correct에 bool이 아닌 값: {not_bool}')
            valid=False
        # [6] 선언한 문항 수(conditions.questions)와 실제 채점한 문항 수가 같아야 한다.
        #     양쪽 모두 같은 문항이 빠지면 [7]의 ID 비교로는 잡히지 않기 때문에 따로 확인한다.
        declared=cond.get('questions') if isinstance(cond,dict) else None
        if declared is not None and (isinstance(declared,bool) or declared!=len(result)):
            reasons.append(f'{side} 문항 수 불일치: questions={declared!r}, correct={len(result)}개')
    # [7] 공통 문항만 남겨 비교하지 않는다. ID 집합이 다르면 비교 자체를 거부한다.
    if valid and bc.keys()!=cc.keys():
        reasons.append(f'문항 ID 불일치: base에만 {sorted(bc.keys()-cc.keys())}, '
                       f'candidate에만 {sorted(cc.keys()-bc.keys())}')


def compare_results(base,candidate):
    """조건·문항을 검증한 뒤 정답 수와 맞음→틀림 문항을 반환합니다.

    반환 키: comparable, reasons, base_correct, candidate_correct, flips, gains
    비교할 수 없으면 두 정답 수와 flips, gains는 None으로 반환합니다.
    필요한 조건: mode, question_hash, questions, levels, output_tokens
    fp는 모델마다 다르므로 비교에서 제외합니다. 다른 조건은 같아야 합니다.
    correct는 같은 문항 ID를 가진 비어 있지 않은 bool 사전이어야 합니다.
    """
    reasons=[]
    # [8] 첫 문제에서 멈추지 않고 이유를 모두 모은다. 한 번 실행으로 고칠 곳을 전부 볼 수 있다.
    _check_conditions(base,candidate,reasons)
    _check_correct(base,candidate,reasons)
    if reasons:
        return {'comparable':False,'reasons':reasons,'base_correct':None,
                'candidate_correct':None,'flips':None,'gains':None}
    bc,cc=base['correct'],candidate['correct']
    return {'comparable':True,'reasons':[],
            'base_correct':sum(bc.values()),        # [9] True=1이므로 합이 곧 정답 수
            'candidate_correct':sum(cc.values()),
            # [10] D66 count_flips의 식. 원본 문항 순서를 그대로 유지한다.
            'flips':[q for q in bc if bc[q] and not cc[q]],
            # [11] (추가) 틀림→맞음. 게이트 판정에는 쓰지 않고 검수 보고서의 특이사항에만 쓴다.
            'gains':[q for q in bc if not bc[q] and cc[q]]}
