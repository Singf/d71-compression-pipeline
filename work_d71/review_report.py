"""(추가 기능) 사람이 최종 검수할 때 보는 후보별 판정 보고서.

판정은 하지 않고 evaluate_gate의 결과를 읽기 쉽게 보여 주기만 한다. 출시 참조 파일은 건드리지 않는다.
"""
from result_checks import compare_results
from release_policy import evaluate_gate,percent
from lesson_io import finite_number

GROUPS=('전제','품질','경량화')
LABEL={'충족':'충족      ','사유':'사유      ','특이사항':'특이사항  '}   # 한글 2칸 기준 폭 10
INDENT=' '*13          # 사유·특이사항이 여러 줄일 때 둘째 줄부터 맞출 들여쓰기 (3 + 10)


def describe_rules(rules):
    """[1] 맨 위에 한 번 보여 줄 적용 기준. 기준이 바뀌어도 어떤 기준의 결과인지 남는다."""
    if 'max_fail_ratio' in rules:
        fail=f'요청 실패 ≤ {percent(rules["max_fail_ratio"])} (전체 요청 수 없으면 0건)'
    else:
        fail='요청 실패 0건'
    if 'max_correct_drop_ratio' in rules:
        drop=f'정답 감소 ≤ {percent(rules["max_correct_drop_ratio"])}'
    else:
        drop=f'정답 감소 ≤ {rules["max_correct_drop"]}개'
    if 'max_flip_ratio' in rules:
        flips=f'맞음→틀림 ≤ {percent(rules["max_flip_ratio"])} (최소 {rules.get("min_flips",0)}개)'
    else:
        flips=f'맞음→틀림 ≤ {rules["max_flips"]}개'
    return ['[적용 기준]',
            f'  전제    조건·문항 동일 / {fail}',
            f'  품질    {drop} / {flips} / 한자 섞인 답 ≤ {percent(rules["max_cjk"])}',
            f'  경량화  가중치 비율 ≤ {rules["max_weight_ratio"]} / '
            f'ttft ≤ {rules["slo_ttft"]}s · gap ≤ {rules["slo_itl"]}s']


def short_ids(ids,limit=10):
    """문항 ID가 많으면 앞 10개만 보이고 나머지는 개수로 줄인다 (1000문항 규모 대비)."""
    shown=', '.join(ids[:limit])
    return f'[{shown}]' if len(ids)<=limit else f'[{shown} 외 {len(ids)-limit}개]'


def _slower_than_base(base,candidate):
    """[2] 같은 동시 요청 수준에서 후보가 원본보다 느린 지점을 찾는다. 값이 잘못된 지점은 건너뛴다."""
    base_points={p.get('동시'):p for p in base.get('curve') or [] if isinstance(p,dict)}
    slower=[]
    for point in candidate.get('curve') or []:
        if not isinstance(point,dict) or point.get('동시') not in base_points:
            continue
        before=base_points[point['동시']]
        for key,label in (('ttft_p99','ttft'),('chunk_gap_p99','gap')):
            b,c=before.get(key),point.get(key)
            if finite_number(b) and finite_number(c) and c>b:
                slower.append(f'동시 {point["동시"]} {label} {b}→{c}s')
    return slower


def notes(base,candidate,comparison,gate):
    """[3] 특이사항: 해당할 때만 넣는다. 사유에 이미 나온 내용은 반복하지 않는다."""
    if not comparison['comparable']:
        return ['나머지 기준 미검사']
    found=[]
    flips_check=next(c for c in gate['checks'] if c['name']=='맞음→틀림')
    if comparison['flips'] and flips_check['ok']:   # 느슨 기준으로 통과했어도 틀린 문항은 검수자가 봐야 한다
        found.append(f'허용 범위 안의 맞음→틀림 {len(comparison["flips"])}개 {short_ids(comparison["flips"])}')
    if comparison['gains']:
        found.append(f'틀림→맞음 {len(comparison["gains"])}개 {short_ids(comparison["gains"])}')
    if comparison['candidate_correct']>comparison['base_correct']:
        found.append(f'정답 수 증가 {comparison["base_correct"]}→{comparison["candidate_correct"]}')
    latency=next(c for c in gate['checks'] if c['name']=='응답 시간')
    if latency['ok']:                       # 응답 시간에서 걸렸다면 이미 사유에 나온다
        slower=_slower_than_base(base,candidate)
        if slower:
            found.append('기준은 통과했지만 원본보다 느림: '+', '.join(slower))
    return found


def _block(label,lines):
    """[4] '사유', '특이사항'처럼 여러 줄일 수 있는 칸을 행바꿈으로 정렬한다.
    한글은 화면에서 두 칸을 차지하므로 이름표 폭을 직접 맞춘 LABEL을 쓴다."""
    first,*rest=lines or ['-']
    return [f'   {LABEL[label]}{first}']+[INDENT+line for line in rest]


def render(cases,rules,title):
    """cases: {사례 이름: (base, candidate)}. 후보별 판정을 행바꿈 위주의 보고서 문자열로 만든다."""
    lines=[f'■ {title}',*describe_rules(rules),'═'*60]
    for name,(base,candidate) in cases.items():
        comparison=compare_results(base,candidate)
        gate=evaluate_gate(base,candidate,rules)
        lines.append('')
        if not comparison['comparable']:
            lines.append(f'▶ {name:<22}불통과 (비교 불가)')
        else:
            lines.append(f'▶ {name:<22}{"통과" if gate["ok"] else "불통과"}')
            # [5] 묶음별 충족 개수. 검사하지 않은 기준(ok=None)은 세지 않는다.
            counts=[]
            for group in GROUPS:
                checked=[c for c in gate['checks'] if c['group']==group and c['ok'] is not None]
                counts.append(f'{group} {sum(c["ok"] for c in checked)}/{len(checked)}')
            lines.append(f'   {LABEL["충족"]}'+' · '.join(counts))
        lines+=_block('사유',gate['reasons'])
        lines+=_block('특이사항',notes(base,candidate,comparison,gate) or ['없음'])
    return '\n'.join(lines)
