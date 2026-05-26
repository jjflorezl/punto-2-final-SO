from fastapi import FastAPI, UploadFile, File, Form, HTTPException
import boto3
from botocore.exceptions import ClientError
from datetime import datetime
import os
from dotenv import load_dotenv

load_dotenv()

app = FastAPI(
    title="Final Sistemas Operativos - FastAPI EC2 S3",
    description="API para subir y consultar imágenes almacenadas en AWS S3",
    version="1.0.0"
)

AWS_ACCESS_KEY_ID = os.getenv("AWS_ACCESS_KEY_ID")
AWS_SECRET_ACCESS_KEY = os.getenv("AWS_SECRET_ACCESS_KEY")
AWS_REGION = os.getenv("AWS_REGION")
BUCKET_NAME = os.getenv("BUCKET_NAME")

s3_client = boto3.client(
    "s3",
    aws_access_key_id=AWS_ACCESS_KEY_ID,
    aws_secret_access_key=AWS_SECRET_ACCESS_KEY,
    region_name=AWS_REGION
)

ALLOWED_EXTENSIONS = ["png", "jpg", "jpeg"]
ALLOWED_CONTENT_TYPES = ["image/png", "image/jpg", "image/jpeg"]


@app.get("/")
def home():
    return {
        "message": "API funcionando correctamente",
        "docs": "/docs"
    }


@app.post("/upload-image")
async def upload_image(
    username: str = Form(...),
    file: UploadFile = File(...)
):
    filename = file.filename

    if not filename:
        raise HTTPException(
            status_code=400,
            detail="Debe enviar una imagen con nombre válido."
        )

    extension = filename.split(".")[-1].lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=415,
            detail="Formato no permitido. Solo se aceptan imágenes PNG, JPG o JPEG."
        )

    if file.content_type not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(
            status_code=415,
            detail="Tipo de archivo no permitido. Solo se aceptan imágenes PNG, JPG o JPEG."
        )

    s3_key = f"{username}/{filename}"

    try:
        s3_client.upload_fileobj(
            file.file,
            BUCKET_NAME,
            s3_key,
            ExtraArgs={
                "ContentType": file.content_type,
                "Metadata": {
                    "username": username,
                    "upload_date": datetime.utcnow().isoformat()
                }
            }
        )

        return {
            "message": "Imagen subida correctamente a S3",
            "username": username,
            "filename": filename,
            "s3_key": s3_key
        }

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error al subir la imagen a S3: {str(e)}"
        )


@app.get("/get-image")
def get_image(
    username: str,
    filename: str
):
    s3_key = f"{username}/{filename}"

    try:
        metadata = s3_client.head_object(
            Bucket=BUCKET_NAME,
            Key=s3_key
        )

        presigned_url = s3_client.generate_presigned_url(
            "get_object",
            Params={
                "Bucket": BUCKET_NAME,
                "Key": s3_key
            },
            ExpiresIn=3600
        )

        upload_date = metadata.get("Metadata", {}).get("upload_date", "No disponible")

        return {
            "message": "Imagen encontrada correctamente",
            "username": username,
            "filename": filename,
            "url": presigned_url,
            "storage_date": upload_date
        }

    except ClientError as e:
        error_code = e.response["Error"]["Code"]

        if error_code == "404":
            raise HTTPException(
                status_code=404,
                detail="No existe el usuario o la imagen solicitada dentro del bucket S3."
            )

        raise HTTPException(
            status_code=500,
            detail=f"Error consultando la imagen en S3: {str(e)}"
        )
