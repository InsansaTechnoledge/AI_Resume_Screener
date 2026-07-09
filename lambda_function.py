from urllib.parse import unquote_plus
import json
import boto3
import uuid
import os
import re
from datetime import datetime
textract = boto3.client("textract")
dynamodb = boto3.resource("dynamodb")
TABLE_NAME = os.environ["DYNAMODB_TABLE"]
table = dynamodb.Table(TABLE_NAME)
REQUIRED_SKILLS = [
    "AWS",
    "EC2",
    "S3",
    "Lambda",
    "IAM",
    "VPC",
    "CloudFormation",
    "Docker",
    "Kubernetes",
    "Terraform",
    "Python",
    "Linux",
    "Git",
    "Jenkins",
    "ECS"
]

def extract_email(text):
    match = re.search(
        r'[\w\.-]+@[\w\.-]+\.\w+',
        text,
        re.IGNORECASE
    )
    return match.group(0) if match else "Not Found"
def extract_phone(text):
    match = re.search(
        r'(\+?\d[\d\s\-]{8,15}\d)',
        text
    )
    return match.group(1) if match else "Not Found"

def extract_name(text):
    ignore = [
        "resume",
        "curriculum",
        "vitae",
        "email",
        "phone",
        "contact",
        "linkedin",
        "github"
    ]
    lines = text.split("\n")
    for line in lines[:10]:
        line = line.strip()
        if len(line) < 3:
            continue
        if any(word in line.lower() for word in ignore):
            continue
        words = line.split()
        if 2 <= len(words) <= 4:
            return line
    return "Unknown Candidate"

def extract_skills(text):
    found = []
    lower_text = text.lower()
    for skill in REQUIRED_SKILLS:
        if skill.lower() in lower_text:
            found.append(skill)
    return found

def lambda_handler(event, context):
    try:
        bucket = event["Records"][0]["s3"]["bucket"]["name"]
        key = unquote_plus(
            event["Records"][0]["s3"]["object"]["key"]
        )
        print(f"Processing {bucket}/{key}")
        textract_response = textract.detect_document_text(
            Document={
                "S3Object": {
                    "Bucket": bucket,
                    "Name": key
                }
            }
        )
        resume_text = ""
        for block in textract_response["Blocks"]:
            if block["BlockType"] == "LINE":
                resume_text += block["Text"] + "\n"

        candidate_name = extract_name(resume_text)
        email = extract_email(resume_text)
        phone = extract_phone(resume_text)
        matched_skills = extract_skills(resume_text)

        score = round(
            (len(matched_skills) / len(REQUIRED_SKILLS)) * 100
        )
        candidate_id = f"resume-{uuid.uuid4().hex[:8]}"
        item = {
            "candidateId": candidate_id,
            "candidateName": candidate_name,
            "email": email,
            "phone": phone,
            "bucket": bucket,
            "resumeFile": key,
            "matchedSkills": matched_skills,
            "matchedSkillCount": len(matched_skills),
            "totalSkills": len(REQUIRED_SKILLS),
            "score": score,
            "uploadedAt": datetime.utcnow().isoformat(),
            "resumeText": resume_text
        }
        table.put_item(Item=item)
        print("Candidate stored successfully.")
        return {
            "statusCode": 200,
            "body": json.dumps({
                "message": "Resume processed successfully.",
                "candidateId": candidate_id,
                "candidateName": candidate_name,
                "email": email,
                "phone": phone,
                "matchedSkills": matched_skills,
                "score": score
            })
        }
    except Exception as e:
        print(str(e))
        return {
            "statusCode": 500,
            "body": json.dumps({

                "error": str(e)
            })
        }
