import json
import boto3
import uuid
import os
import re
textract = boto3.client("textract")
comprehend = boto3.client("comprehend")
dynamodb = boto3.resource("dynamodb")
TABLE_NAME = os.environ["DYNAMODB_TABLE"]
table = dynamodb.Table(TABLE_NAME)
def extract_email(text):
    match = re.search(
        r'[\w\.-]+@[\w\.-]+\.\w+',
        text
    )
    if match:
        return match.group(0)

    return "Not Found"
def extract_name(text):
    lines = text.split("\n")
    for line in lines[:5]:
        line = line.strip()
        if len(line.split()) >= 2:
            return line
    return "Unknown Candidate"
def lambda_handler(event, context):
    try:
        bucket = event["Records"][0]["s3"]["bucket"]["name"]
        key = event["Records"][0]["s3"]["object"]["key"]
        print(f"Processing file: {key}")
        response = textract.detect_document_text(
            Document={
                "S3Object": {
                    "Bucket": bucket,
                    "Name": key
                }
            }
        )

        resume_text = ""
        for block in response["Blocks"]:

            if block["BlockType"] == "LINE":
                resume_text += block["Text"] + "\n"

        print("Text extraction completed")
        entities_response = comprehend.detect_entities(
            Text=resume_text[:5000],
            LanguageCode="en"
        )
        entities = []

        for entity in entities_response["Entities"]:
            entities.append(entity["Text"])
        entities = list(set(entities))
        print("Entities extracted")
        candidate_id = str(uuid.uuid4())
        candidate_name = extract_name(resume_text)
        email = extract_email(resume_text)

        required_skills = [
            "AWS",
            "S3",
            "EC2",
            "Lambda",
            "Docker",
            "Python",
            "Terraform",
            "CloudFront"
        ]
        matched_skills = []
        for skill in required_skills:
            if skill.lower() in resume_text.lower():
                matched_skills.append(skill)
        score = round(
            (len(matched_skills) / len(required_skills))
            * 100
        )

        table.put_item(
            Item={
                "candidateId": candidate_id,
                "name": candidate_name,
                "email": email,
                "resumeFile": key,
                "skills": matched_skills,
                "entities": entities,
                "score": score,
                "resumeText": resume_text[:3000]
            }
        )

        print("Candidate saved")
        return {
            "statusCode": 200,
            "body": json.dumps({
                "candidateId": candidate_id,
                "score": score
            })
        }
    except Exception as e:
        print(str(e))
        return {
            "statusCode": 500,
            "body": json.dumps(str(e))
        }