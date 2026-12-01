import math
from lesson_io import finite_number
from result_checks import compare_results

# [1] 기준 7개를 묶음 3개로 나눈다. 사유 표시와 검수 보고서가 이 순서를 그대로 쓴다.
#     노트북 표의 "정답 감소·맞음→틀림"은 성격이 달라 두 기준으로 나눴다.
CRITERIA=(('전제','조건·문항'),('전제','요청 실패'),
          ('품질','정답 감소'),('품질','맞음→틀림'),('품질','한자 섞인 답'),
          ('경량화','가중치 비율'),('경량화','응답 시간'))


def percent(ratio):
    """0.003 → '0.3%' 처럼 사람이 읽기 쉬운 백분율 문자열."""
    return f'{ratio*100:g}%'


def allowed_count(rules,total,count_key,ratio_key,min_key=None):
    """허용 개수와 그 계산 근거를 반환한다.

    [2] (변경) 비율 기준이 있으면 '문항 수 × 비율'을 내림한 값을 쓰고, 최소 허용 개수가 있으면
        그보다 작아지지 않게 한다. 비율 기준이 없으면 노트북의 개수 기준을 그대로 쓴다.
        공개 테스트의 DEFAULT_RULES는 개수 기준이므로 이 분기 덕분에 테스트가 계속 통과한다.
    """
    if ratio_key in rules:
        by_ratio=math.floor(total*rules[ratio_key]+1e-9)   # 1e-9: 2.9999… 같은 부동소수 오차 보정
        minimum=rules.get(min_key,0) if min_key else 0
        basis=f'{total}문항 × {percent(rules[ratio_key])}'+(f', 최소 {minimum}개' if min_key else '')
        return max(minimum,by_ratio),basis
    return rules[count_key],'개수 기준'


def _failures(base,candidate,rules):
    # [3] (변경) 요청 실패 기준
    #     - 전체 요청 수('전체 요청')가 있으면 실패율을 max_fail_ratio(0.3%)와 비교한다.
    #     - 실습 자료에는 실패 건수만 있고 전체 요청 수가 없다(실습파일 Step 0).
    #       분모가 없을 때 유리하게 추정하지 않고 가장 엄격한 0건 기준을 쓴다.
    #     - 문항 수를 분모로 쓰지 않는다. 동시 요청 수준별 반복 요청과 맞지 않기 때문이다.
    problems=[]
    for side,data in (('base',base),('candidate',candidate)):
        failed,total=data.get('요청 실패'),data.get('전체 요청')
        if not finite_number(failed) or failed<0:
            problems.append(f'{side} 요청 실패 기록이 없거나 잘못됨: {failed!r}')
        elif 'max_fail_ratio' in rules and finite_number(total) and total>0:
            if failed/total>rules['max_fail_ratio']:
                problems.append(f'{side} 요청 실패율 {failed}/{total} > {percent(rules["max_fail_ratio"])}')
        elif failed!=0:
            note='전체 요청 수가 없어 0건 기준 적용' if 'max_fail_ratio' in rules else '0건이어야 함'
            problems.append(f'{side} 요청 실패 {failed}건 ({note})')
    return problems


def _correct_drop(comparison,total,rules):
    # [4] 정답 총수 감소. 엄격 항목(0.3%).
    drop=comparison['base_correct']-comparison['candidate_correct']
    limit,basis=allowed_count(rules,total,'max_correct_drop','max_correct_drop_ratio')
    return [f'정답 {drop}개 감소 (허용 {limit}개: {basis})'] if drop>limit else []


def _flips(comparison,total,rules):
    # [5] 맞음→틀림. 느슨 항목(1% + 최소 허용 개수). 총수가 같아도 flip이 많으면 차단된다.
    flips=comparison['flips']
    limit,basis=allowed_count(rules,total,'max_flips','max_flip_ratio','min_flips')
    if len(flips)<=limit:
        return []
    shown=', '.join(flips[:10])+(f' 외 {len(flips)-10}개' if len(flips)>10 else '')   # 1000문항 규모 대비
    return [f'맞음→틀림 {len(flips)}개 [{shown}] (허용 {limit}개: {basis})']


def _language(candidate,rules):
    # [6] 후보의 한자 섞인 답 비율. 원래 비율이라 기준값만 0.3%로 바꿨다. 0~1 밖이나 누락은 잘못된 입력.
    value=(candidate.get('output') or {}).get('한자 섞인 답 비율')
    if not finite_number(value) or not 0<=value<=1:
        return [f'한자 섞인 답 비율이 없거나 잘못됨: {value!r}']
    if value>rules['max_cjk']:
        return [f'한자 섞인 답 비율 {percent(value)} > {percent(rules["max_cjk"])}']
    return []


def _weight(base,candidate,rules):
    # [7] 양쪽 가중치는 양의 유한한 수여야 한다. 누락을 0으로 채우면 비율이 0이 되어 잘못 통과한다.
    problems,weights=[],{}
    for side,data in (('base',base),('candidate',candidate)):
        value=(data.get('startup') or {}).get('weights_gib')
        if not finite_number(value) or value<=0:
            problems.append(f'{side} 가중치 측정값이 없거나 잘못됨: {value!r}')
        else:
            weights[side]=value
    if len(weights)==2:
        ratio=weights['candidate']/weights['base']
        if ratio>rules['max_weight_ratio']:
            problems.append(f'가중치 비율 {ratio:.3f} > {rules["max_weight_ratio"]}')
    return problems


def meets_slo(point,rules):
    """운용 조건 하나가 실패 0이고 두 SLO를 모두 지키는지. 값이 빠지거나 잘못되면 False."""
    if not isinstance(point,dict):
        return False
    fail,ttft,gap=point.get('실패'),point.get('ttft_p99'),point.get('chunk_gap_p99')
    return (all(finite_number(v) and v>=0 for v in (fail,ttft,gap))
            and fail==0 and ttft<=rules['slo_ttft'] and gap<=rules['slo_itl'])


def _latency(candidate,rules):
    # [8] 후보의 운용 조건(curve) 중 SLO를 지키는 조건이 하나 이상 있어야 한다.
    curve=candidate.get('curve')
    if not isinstance(curve,list) or not curve:
        return ['응답 시간 측정(curve)이 없음']
    if any(meets_slo(point,rules) for point in curve):
        return []
    worst=[(p.get('동시'),p.get('ttft_p99'),p.get('chunk_gap_p99')) for p in curve if isinstance(p,dict)]
    return [f'SLO(ttft ≤ {rules["slo_ttft"]}s, gap ≤ {rules["slo_itl"]}s, 실패 0) 만족 조건 없음: '
            +', '.join(f'동시 {c}: ttft {t}s · gap {g}s' for c,t,g in worst)]


def _result(details):
    """기준별 세부 결과(details: 이름 → 문제 목록)를 게이트 결과로 묶는다."""
    checks=[{'group':group,'name':name,'ok':(None if details[name] is None else not details[name]),
             'details':details[name] or []} for group,name in CRITERIA]
    # [9] 사유 앞에 묶음 표시를 붙인다. 검수자가 어디서 걸렸는지 바로 본다.
    reasons=[f'[{c["group"]}] {d}' for c in checks for d in c['details']]
    return {'ok':not reasons,'reasons':reasons,'checks':checks}


def evaluate_gate(base,candidate,rules):
    """통과하면 {'ok': True, 'reasons': []}, 실패하면 이유 목록을 반환합니다.

    비교 불가, 요청 실패/누락, 정답 감소, flip, 가중치/언어/응답 시간 기준을 검사합니다.
    빠진 측정값을 0으로 바꾸지 않습니다. 이번 단계는 파일을 변경하지 않습니다.
    (추가) checks: 기준 7개 각각의 묶음·통과 여부(ok)·세부 사유. 검사하지 않은 기준은 ok=None.
    """
    comparison=compare_results(base,candidate)
    # [10] 같은 조건에서 잰 결과가 아니면 수치를 비교할 의미가 없다. 나머지 기준은 검사하지 않는다(None).
    if not comparison['comparable']:
        details={name:None for _,name in CRITERIA}
        details['조건·문항']=comparison['reasons']
        return _result(details)
    total=len(base['correct'])
    # [11] 첫 실패에서 멈추지 않고 모든 기준을 확인해 이유를 모은다. 사람이 최종 검수할 때 한 번에 본다.
    return _result({'조건·문항':[],
                    '요청 실패':_failures(base,candidate,rules),
                    '정답 감소':_correct_drop(comparison,total,rules),
                    '맞음→틀림':_flips(comparison,total,rules),
                    '한자 섞인 답':_language(candidate,rules),
                    '가중치 비율':_weight(base,candidate,rules),
                    '응답 시간':_latency(candidate,rules)})
