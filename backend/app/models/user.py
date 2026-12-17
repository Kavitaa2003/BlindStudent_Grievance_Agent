from enum import Enum


class UserRole(str, Enum):
    STUDENT = "STUDENT"
    OFFICER = "OFFICER"
    ADMIN = "ADMIN"

# Mongo document shape:
# {
#   "_id": ObjectId, "userId": "U1001", "name": str, "email": str,
#   "passwordHash": str, "role": UserRole, "department": str | None,
#   "isBlindOrVisuallyImpaired": bool,
#   "accessibilitySettings": {
#       "speechToText": bool, "textToSpeech": bool, "autoSpeak": bool,
#       "speechRate": float, "highContrast": bool, "largeText": bool,
#       "reducedMotion": bool
#   },
#   "createdAt": datetime, "updatedAt": datetime
# }
