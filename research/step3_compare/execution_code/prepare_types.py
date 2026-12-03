"""Map the existing reviewed delisting ledger on Lemon; publish aggregates only."""
from pathlib import Path
import hashlib
import json
import re
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / 'private/type_sources/causes443.csv'
RAW = ROOT / 'private/type_sources/BDT_Trdchg.csv'
V1 = Path('/home/lemon/LLMworkspace/fdrsf_parameter_evidence_full_comparison_v1_20261202/validation_full/private/input_v1')


def save(path, data):
    with path.open('x') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write('\n')


def main():
    raw = RAW.read_bytes()
    source = pd.read_csv(SOURCE, dtype=str).fillna('')
    targets = []
    for y in [2023, 2024, 2025]:
        f = pd.read_parquet(V1 / f'baseline/data/{y}_train_rows.parquet', columns=['code', 'annual_event', 'label_cutoff'])
        assert f.label_cutoff.nunique() == 1
        targets.append(pd.DataFrame(dict(code=sorted(f.loc[f.annual_event.eq(1), 'code'].unique()),
                                        deployment_year=y, cutoff=f.label_cutoff.iloc[0])))
    targets = pd.concat(targets, ignore_index=True)
    records = source[source.code.isin(targets.code) & source.event2.eq('1')].copy()
    assert records.code.is_unique
    assert set(targets.code) == set(records.code), 'Training delisting ledger coverage mismatch'
    joined = targets.merge(records, on='code', validate='many_to_one')
    assert (pd.to_datetime(joined.evidence_date) < pd.to_datetime(joined.cutoff)).all(), 'Evidence after deployment cutoff'
    for row in records.itertuples():
        match = re.fullmatch(r'bytes\[(\d+):(\d+)\)', row.raw_source_location)
        assert match is not None, 'Missing original evidence byte location'
        excerpt = raw[int(match[1]):int(match[2])]
        assert hashlib.sha256(excerpt).hexdigest() == row.raw_source_sha256, 'Original evidence excerpt hash mismatch'
    records['delisting_type'] = records.model_cause.map(lambda x: 'trading' if x == '交易类退市' else 'other')
    records.loc[records.unknown_reason.str.lower().eq('true'), 'delisting_type'] = 'other'
    trading = records[records.delisting_type.eq('trading')]
    assert trading.announcement_excerpt.str.contains('交易类|面值|1元|一元|1 元|一 元|股东人数|成交量|市值|低于.*面').all()
    types = records[['code', 'delisting_type']].sort_values('code')
    types.to_csv(ROOT / 'private/delisting_types.csv', index=False, mode='x')
    # Keep provenance and company identifiers only in the private directory.
    joined = joined.merge(types, on='code', validate='many_to_one')
    joined.to_csv(ROOT / 'private/delisting_type_provenance.csv', index=False, mode='x')
    counts = []
    for year, f in [('union', records), *list(joined.groupby('deployment_year'))]:
        counts.append(dict(deployment_year=str(year), companies=len(f), trading=int(f.delisting_type.eq('trading').sum()),
                           other=int(f.delisting_type.eq('other').sum()), unknown_mapped_other=int(f.unknown_reason.str.lower().eq('true').sum())))
    pd.DataFrame(counts).to_csv(ROOT / 'audit/delisting_type_counts.csv', index=False, mode='x')
    evidence = dict(status='available_verified', typed_runs_enabled=True,
                    source_ledger='landmark_1m_v1/input/causes443.csv',
                    raw_source='BDT_Trdchg.csv',
                    source_ledger_sha256=hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
                    raw_source_sha256=hashlib.sha256(raw).hexdigest(),
                    output_sha256=hashlib.sha256((ROOT / 'private/delisting_types.csv').read_bytes()).hexdigest(),
                    classification_field='model_cause', additional_fields=['unknown_reason', 'evidence_date', 'classification_source', 'announcement_excerpt', 'raw_source_location', 'raw_source_sha256'],
                    mapping={'交易类退市': 'trading', 'other_or_unresolved': 'other'},
                    definition='Trading-type forced delisting: price/market-cap/volume/shareholder-count; all other causes or unresolved cases map to other.',
                    coverage_companies=len(records), missing_classifications=0, matched_raw_excerpt_hashes=len(records),
                    cutoff_check='Every matched evidence_date precedes each applicable deployment cutoff; training annual_event=1 only.',
                    independent_company_counts=counts,
                    limitations='Reuses the existing reviewed source ledger and verifies saved raw excerpt bytes; original web pages were not all retrieved again. Two unresolved cases map to other by the requested rule.',
                    private_files_retained_on='Lemon')
    save(ROOT / 'audit/delisting_type_source.json', evidence)
    print(json.dumps(evidence, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    main()
