import pytest
from lesson_data import example_pair,DEFAULT_RULES
from release_policy import evaluate_gate

# [1] 테스트가 쓰는 비율 기준. 노트북 RULES와 같은 값이지만 여기 따로 고정한다.
#     RULES의 임시값(0.3%)을 나중에 조정해도 이 테스트는 "허용 개수 계산 규칙"만 검사하도록.
RATIO_RULES={'max_fail_ratio':0.003,'max_correct_drop_ratio':0.003,'max_flip_ratio':0.01,'min_flips':0,
             'max_cjk':0.003,'max_weight_ratio':0.45,'slo_ttft':2.0,'slo_itl':0.1}


def check(gate,name):
    """기준 하나의 통과 여부(True/False)를 꺼낸다. 어느 기준에서 걸렸는지까지 확인하기 위함."""
    return next(c['ok'] for c in gate['checks'] if c['name']==name)


def large_pair(n=1000,flips=0,gains=0):
    """[2] n문항 자료. 원본은 앞 900개 정답. 후보는 앞에서 flips개를 틀리고, 원본이 틀린 문항 중 gains개를 맞힌다.
    나머지 측정값(가중치·응답 시간 등)은 example_pair의 통과 값을 그대로 쓴다."""
    base,candidate=example_pair()
    for data in (base,candidate):
        data['conditions']['questions']=n
    base['correct']={f'Q{i}':i<=900 for i in range(1,n+1)}
    candidate['correct']=dict(base['correct'])
    for i in range(1,flips+1):
        candidate['correct'][f'Q{i}']=False
    for i in range(901,901+gains):
        candidate['correct'][f'Q{i}']=True
    return base,candidate


# ── (b) 비율 기준의 허용 개수 경계 ─────────────────────────────────────────────
# 막는 위험: 비율 → 개수 변환(내림·최소 허용 개수)이 바뀌어 허용 폭이 몰래 넓어지거나 좁아지는 것.
#           공개 테스트는 개수 기준(DEFAULT_RULES)만 쓰므로 이 부분을 전혀 검사하지 않는다.
@pytest.mark.parametrize('flips,gains,expected,failed_check',[
    (3,0,True,None),          # 정답 3개 감소 = 1000 × 0.3% → 허용 경계 안
    (4,0,False,'정답 감소'),   # 4개 감소 → 한 개 초과. flip은 4개라 1% 안이므로 정답 감소에서만 걸려야 한다
    (10,7,True,None),         # flip 10개 = 1000 × 1% 경계, 순감소 3개 → 둘 다 경계 안
    (11,8,False,'맞음→틀림'),  # flip 11개 → 초과. 순감소는 3개 그대로라 맞음→틀림에서만 걸려야 한다
])
def test_ratio_allowed_count_1000(flips,gains,expected,failed_check):
    gate=evaluate_gate(*large_pair(flips=flips,gains=gains),RATIO_RULES)
    assert gate['ok'] is expected
    if failed_check:
        assert check(gate,failed_check) is False
        assert [c['name'] for c in gate['checks'] if c['ok'] is False]==[failed_check]   # 다른 기준은 통과


@pytest.mark.parametrize('min_flips,expected',[(0,False),(1,True)])
def test_min_flips_small_sample(min_flips,expected):
    # 8문항 × 1% = 0.08 → 내림하면 0개. 비율만으로는 flip 1개도 막힌다.
    # 최소 허용 개수(min_flips)를 1로 올린 느슨한 사본(Step 6)에서만 flip 1개·gain 1개가 통과해야 한다.
    base,candidate=example_pair()
    candidate['correct']['Q1']=False;candidate['correct']['Q7']=True     # same_total_flip과 같은 변화
    gate=evaluate_gate(base,candidate,{**RATIO_RULES,'min_flips':min_flips})
    assert gate['ok'] is expected and check(gate,'맞음→틀림') is expected


# ── (c) 요청 실패의 분모 ──────────────────────────────────────────────────────
# 막는 위험: 전체 요청 수가 없을 때 분모를 짐작해(예: 1000건이라 가정) 실패율을 작게 만들어 통과시키는 것.
#           분모가 없으면 유리하게 추정하지 않고 0건 기준을 써야 한다 (빠진 값을 0으로 채우지 않는 원칙과 같다).
@pytest.mark.parametrize('failed,total,expected',[
    (0,None,True),     # 분모 없음 + 실패 0건 → 통과 (대조군: 분모가 없다는 것만으로 막지는 않는다)
    (1,None,False),    # 분모 없음 + 실패 1건 → 0건 기준으로 차단
    (3,1000,True),     # 3/1000 = 정확히 0.3% → 경계 안
    (4,1000,False),    # 4/1000 = 0.4% → 초과
])
def test_fail_ratio_denominator(failed,total,expected):
    base,candidate=example_pair()
    candidate['요청 실패']=failed
    if total is not None:
        candidate['전체 요청']=total
    gate=evaluate_gate(base,candidate,RATIO_RULES)
    assert gate['ok'] is expected and check(gate,'요청 실패') is expected


def test_count_rules_unchanged():
    # [3] 개수 기준(DEFAULT_RULES)에서는 분모가 있어도 비율을 쓰지 않는다.
    #     비율 기준을 추가하면서 노트북 원래 규칙(실패 0건)이 바뀌지 않았는지 확인한다.
    base,candidate=example_pair()
    candidate['요청 실패']=1;candidate['전체 요청']=100000
    assert evaluate_gate(base,candidate,DEFAULT_RULES)['ok'] is False
