import time
from pathlib import Path
from lesson_io import read,write,sha,pair_paths
from release_policy import evaluate_gate

def release(pair_file,rules_file,root,approved=False,purpose='rehearsal'):
    base_file,candidate_file=pair_paths(pair_file)
    base,candidate=read(base_file),read(candidate_file)
    # [1] 작성 1: 게이트 결과는 통과·불통과와 관계없이 root/gate.json에 남긴다.
    #     실패했을 때도 "왜 막혔는지"가 파일로 남아야 나중에 검수할 수 있다.
    gate=evaluate_gate(base,candidate,read(rules_file))
    write(Path(root)/'gate.json',gate)
    # [2] 작성 2: 불통과면 여기서 끝낸다. 승인 확인·출시 기록 갱신까지 가지 않으므로
    #     current.json은 손대지 않는다 (D68: gate 실패 시 promote가 실행되지 않는 구조).
    if not gate['ok']:
        return {'ok':False,'changed':False,'reasons':gate['reasons']}

    # [3] 게이트 통과는 "출시해도 된다"는 근거일 뿐이다. 사람의 승인이 있어야 실제로 바꾼다.
    if not approved:
        raise PermissionError('승인(approved=True) 없이는 출시 기록을 바꾸지 않습니다.')
    if purpose not in ['rehearsal','measured']:
        raise ValueError('purpose는 rehearsal 또는 measured입니다.')
    # measured는 양쪽 conditions.mode가 gpu인 자료만 허용합니다.
    # 합성 자료의 mode를 바꾸어 측정으로 표시하지 않습니다.
    # [4] 원본·후보 둘 다 실제 GPU에서 잰 자료여야 '측정'이라고 부를 수 있다.
    #     (mode가 서로 다르면 Step 1 비교에서 이미 막히므로, 여기 오는 건 둘 다 같은 mode인 경우다.)
    if purpose=='measured' and not all(data['conditions'].get('mode')=='gpu' for data in (base,candidate)):
        raise ValueError('measured는 base·candidate 모두 conditions.mode가 gpu인 자료만 허용합니다.')

    root=Path(root)
    record={'release_id':purpose+'-'+sha(candidate_file)[:12]+'-'+sha(rules_file)[:8],
            'purpose':purpose,'candidate_model':candidate['model'],
            'candidate_sha256':sha(candidate_file),'baseline_sha256':sha(base_file),
            'rules_sha256':sha(rules_file),'source_mode':candidate['conditions']['mode'],
            'created_at':time.time()}
    current=root/'current.json'
    previous=root/'previous.json'
    # [5] 작성 3: 같은 후보·같은 기준(=같은 release_id)이 이미 current면 아무것도 바꾸지 않는다.
    #     여기서 previous를 덮으면 진짜 이전 기록이 사라져 복구할 곳이 없어진다 (D66 already_logged).
    if current.exists() and read(current)['release_id']==record['release_id']:
        return {'ok':True,'changed':False,'release':read(current)}
    # [6] 작성 4: 순서가 중요하다. 기존 current를 previous로 먼저 옮긴 뒤 새 기록을 current에 쓴다.
    #     write()는 임시 파일에 쓴 뒤 교체하므로 중간에 멈춰도 반쯤 쓴 파일이 남지 않는다.
    if current.exists():
        write(previous,read(current))
    write(current,record)
    return {'ok':True,'changed':True,'release':record}

def rollback(root):
    """previous.json을 current.json으로 복구하고 복구한 기록을 반환합니다.
    previous가 없으면 FileNotFoundError를 발생시킵니다. previous는 유지합니다.
    """
    # [7] D66 Step 6 rollback의 MLflow 별칭 이동을 파일 복사로 바꿨다.
    #     previous가 없으면 되돌릴 곳이 없으므로 current를 건드리지 않고 멈춘다.
    previous=Path(root)/'previous.json'
    if not previous.exists():
        raise FileNotFoundError(f'되돌릴 이전 출시 기록이 없습니다: {previous}')
    record=read(previous)
    write(Path(root)/'current.json',record)
    return record
