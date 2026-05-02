import os
import boto3
from typing import Optional

S3_BUCKET = os.getenv("S3_BUCKET", "ai-employment-coaching-platform")
s3 = boto3.client("s3")

def upload_fileobj(fileobj, key: str, content_type: Optional[str] = None):
    extra = {}
    if content_type:
        extra["ExtraArgs"] = {"ContentType": content_type}
    if extra:
        return s3.upload_fileobj(fileobj, S3_BUCKET, key, **extra)
    return s3.upload_fileobj(fileobj, S3_BUCKET, key)

def get_object_bytes(key: str) -> bytes:
    obj = s3.get_object(Bucket=S3_BUCKET, Key=key)
    return obj["Body"].read()

def put_json(key: str, json_bytes: bytes):
    # ContentType 지정해두면 다운로드/브라우저 처리도 편함
    return s3.put_object(Bucket=S3_BUCKET, Key=key, Body=json_bytes, ContentType="application/json")
