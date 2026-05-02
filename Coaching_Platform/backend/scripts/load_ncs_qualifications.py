# scripts/load_ncs_qualifications.py
import sys, os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import boto3
import pandas as pd
import io
import warnings
warnings.filterwarnings("ignore")

from backend.db.session import SessionLocal
from backend.db.models import NcsQualification

S3_BUCKET = "ai-employment-coaching-platform"
S3_KEY = "ncs/ncs_qualification.csv"


def download_csv_from_s3() -> pd.DataFrame:
    s3 = boto3.client("s3")
    obj = s3.get_object(Bucket=S3_BUCKET, Key=S3_KEY)
    content = obj["Body"].read()
    return pd.read_csv(io.BytesIO(content), encoding="cp949")


def normalize_row(row: pd.Series) -> dict:
    """실제 컬럼명 기준 매핑 (확인 완료)"""
    return {
        "ncs_code": str(row["능력단위코드"]).strip(),        # 예: "1501020104_19v3"
        "ncs_code_numeric": str(row["능력단위코드"]).split("_")[0].strip(),  # 예: "1501020104" ← L11 매핑용
        "qualification_code": str(row["자격종목코드"]).strip(),
        "qualification_name": str(row["자격종목명"]).strip(),
        "unit_type_code": str(row["능력단위유형코드"]).strip(),
        "unit_type_name": str(row["능력단위유형명"]).strip(),
        "min_unit_hours": int(row["최소훈련시간"] or 0),
        "total_hours": int(row["훈련기준시간합계"] or 0),
        "mandatory_hours": int(row["필수능력단위기준시간"] or 0),
        "optional_hours": int(row["선택능력단위기준시간"] or 0),
        "basic_hours": int(row["직무기초능력기준시간"] or 0),
        "exam_org": str(row["시험기관명"]).strip() or None,
        "ncs_name": str(row["능력단위명"]).strip() or None,
        "version": str(row["기준버전"]).strip() or None,
    }


def load():
    print("S3에서 파일 다운로드 중...")
    df = download_csv_from_s3()
    print(f"총 {len(df)}행 로드됨")

    db = SessionLocal()
    try:
        deleted = db.query(NcsQualification).delete()
        db.commit()
        print(f"기존 데이터 {deleted}건 삭제")

        batch = []
        skipped = 0

        for i, (_, row) in enumerate(df.iterrows()):
            try:
                data = normalize_row(row)
                if not data["ncs_code"] or not data["qualification_name"]:
                    skipped += 1
                    continue
                batch.append(NcsQualification(**data))
            except Exception as e:
                skipped += 1
                continue

            if len(batch) >= 1000:
                db.bulk_save_objects(batch)
                db.commit()
                print(f"  {i+1}행 처리 완료...")
                batch = []

        if batch:
            db.bulk_save_objects(batch)
            db.commit()

        total = db.query(NcsQualification).count()
        print(f"완료: {total}개 저장, {skipped}개 스킵")

    finally:
        db.close()


if __name__ == "__main__":
    load()
