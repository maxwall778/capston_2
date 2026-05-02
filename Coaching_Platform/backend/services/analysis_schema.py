ANALYSIS_SCHEMA = {
    "name": "resume_coverletter_analysis",
    "strict": True,
    "schema": {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "has_resume": {"type": "boolean"},
            "has_cover_letter": {"type": "boolean"},

            "total_score": {
                "type": "integer",
                "minimum": 0,
                "maximum": 100,
                },
            "competency_scores": {
                "type": "object",
                "description": "5개 역량별 점수 + 근거 + 개선방향",
                "properties": {
                    "technical": {
                        "type": "object",
                        "properties": {
                            "score":       {"type": "integer", "description": "기술역량 점수 (0-100)"},
                            "reason":      {"type": "string",  "description": "점수 근거 1-2문장"},
                            "improvement": {"type": "string",  "description": "개선방향 1문장"}
                        },
                        "required": ["score", "reason", "improvement"],
                        "additionalProperties": False
                    },
                    "passion": {
                        "type": "object",
                        "properties": {
                            "score":       {"type": "integer", "description": "열정 점수 (0-100)"},
                            "reason":      {"type": "string",  "description": "점수 근거 1-2문장"},
                            "improvement": {"type": "string",  "description": "개선방향 1문장"}
                        },
                        "required": ["score", "reason", "improvement"],
                        "additionalProperties": False
                    },
                    "communication": {
                        "type": "object",
                        "properties": {
                            "score":       {"type": "integer", "description": "커뮤니케이션 점수 (0-100)"},
                            "reason":      {"type": "string",  "description": "점수 근거 1-2문장"},
                            "improvement": {"type": "string",  "description": "개선방향 1문장"}
                        },
                        "required": ["score", "reason", "improvement"],
                        "additionalProperties": False
                    },
                    "collaboration": {
                        "type": "object",
                        "properties": {
                            "score":       {"type": "integer", "description": "협업 점수 (0-100)"},
                            "reason":      {"type": "string",  "description": "점수 근거 1-2문장"},
                            "improvement": {"type": "string",  "description": "개선방향 1문장"}
                        },
                        "required": ["score", "reason", "improvement"],
                        "additionalProperties": False
                    },
                    "problem_solving": {
                        "type": "object",
                        "properties": {
                            "score":       {"type": "integer", "description": "문제해결 점수 (0-100)"},
                            "reason":      {"type": "string",  "description": "점수 근거 1-2문장"},
                            "improvement": {"type": "string",  "description": "개선방향 1문장"}
                        },
                        "required": ["score", "reason", "improvement"],
                        "additionalProperties": False
                    }
                },
                "required": ["technical", "passion", "communication", "collaboration", "problem_solving"],
                "additionalProperties": False
            },


            "score_breakdown": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "job_fit": {
                        "type": "integer",
                        "minimum": 0,
                        "maximum": 100,
                    },
                    "completeness": {
                        "type": "integer",
                        "minimum": 0,
                        "maximum": 100,
                    },
                    "specificity": {
                        "type": "integer",
                        "minimum": 0,
                        "maximum": 100,
                    },
                    "cover_persuasiveness": {
                        "type": "integer",
                        "minimum": 0,
                        "maximum": 100,
                    },
                    "growth_potential": {
                        "type": "integer",
                        "minimum": 0,
                        "maximum": 100,
                    },
                },
                "required": [
                    "job_fit",
                    "completeness",
                    "specificity",
                    "cover_persuasiveness",
                    "growth_potential",
                ],
            },

            "resume": {
                "anyOf": [
                    {
                        "type": "object",
                        "additionalProperties": False,
                        "properties": {
                            "summary": {"type": "string"},
                            "strengths": {
                                "type": "array",
                                "items": {"type": "string"},
                            },
                            "target_job_skills": {
                                "type": "array",
                                "items": {"type": "string"},
                            },
                            "extracted_skills": {
                                "type": "array",
                                "items": {"type": "string"},
                            },
                            "missing_skills": {
                                "type": "array",
                                "items": {"type": "string"},
                            },
                            "skill_recommendations": {
                                "type": "array",
                                "items": {
                                    "type": "object",
                                    "additionalProperties": False,
                                    "properties": {
                                        "skill": {"type": "string"},
                                        "reason": {"type": "string"},
                                        "action": {"type": "string"},
                                    },
                                    "required": [
                                        "skill",
                                        "reason",
                                        "action",
                                    ],
                                },
                            },
                            "score": {
                                "type": "integer",
                                "minimum": 0,
                                "maximum": 100,
                            },

                            # 자격증 추천 리스트
                            "recommended_qualifications": {
                                "type": "array",
                                "items": {
                                    "type": "object",
                                    "additionalProperties": False,
                                    "properties": {
                                        "name": {
                                            "type": "string"
                                        },  # 자격증명 (예: 정보처리기사)
                                        "code": {
                                            "type": "string"
                                        },  # 종목 코드
                                        "reason": {
                                            "type": "string"
                                        },  # 이 자격증을 추천하는 이유
                                        "estimated_total_hours": {
                                            "type": "integer"
                                        },  # NCS 기준 총 학습 시간(대략)
                                        "ncs_units": {
                                            "type": "array",
                                            "items": {
                                                "type": "object",
                                                "additionalProperties": False,
                                                "properties": {
                                                    "code": {
                                                        "type": "string"
                                                    },  # NCS 능력단위 코드
                                                    "name": {
                                                        "type": "string"
                                                    },  # NCS 능력단위 명
                                                    "role": {
                                                        "type": "string"
                                                    },  # 필수/선택 등(있으면)
                                                },
                                                "required": [
                                                    "code",
                                                    "name",
                                                    "role",
                                                ],
                                            },
                                        },
                                    },
                                    "required": [
                                        "name",
                                        "code",
                                        "reason",
                                         "estimated_total_hours",
                                         "ncs_units",   
                                    ],
                                },
                            },

                            # 학습 계획 요약
                            "learning_plan": {
                                "type": "object",
                                "additionalProperties": False,
                                "properties": {
                                    "summary": {
                                        "type": "string"
                                    },  # 전체 학습 전략 요약
                                    "estimated_weeks": {
                                        "type": "integer"
                                    },  # 대략 몇 주 걸리는지
                                    "weekly_hours": {
                                        "type": "integer"
                                    },  # 주당 권장 학습 시간
                                    "study_paths": {
                                        "type": "array",
                                        "items": {
                                            "type": "object",
                                            "additionalProperties": False,
                                            "properties": {
                                                "type": {
                                                    "type": "string"
                                                }, 
                                                "description": {
                                                    "type": "string"
                                                }, 
                                            },
                                            "required": [
                                                "type",
                                                "description",
                                            ],
                                        },
                                    },
                                },
                                "required": [
                                    "summary",
                                    "estimated_weeks",  
                                    "weekly_hours",    
                                    "study_paths",  
                                ],
                            },
                        },
                        "required": [
                            "summary",
                            "strengths",
                            "target_job_skills",
                            "extracted_skills",
                            "missing_skills",
                            "skill_recommendations",
                            "score",
                            "recommended_qualifications",
                            "learning_plan",
                        ],
                    },
                    {"type": "null"},
                ]
            },

            "cover_letter": {
                "anyOf": [
                    {
                        "type": "object",
                        "additionalProperties": False,
                        "properties": {
                            "motivation_feedback": {        # 지원동기
                                "type": "array",
                                "items": {"type": "string"},
                            },
                            "experience_feedback": {        # 직무관련 및 문제해결 경험
                                "type": "array",
                                "items": {"type": "string"},
                            },
                            "collaboration_feedback": {       # 협업 경험
                                "type": "array",
                                "items": {"type": "string"},
                            },
                            "aspiration_feedback": {          # 입사 후 포부
                            "type": "array",
                            "items": {"type": "string"},
                        },
                            "rewrite_suggestions": {        # 자기소개서 문장별 구체적 개선 제안
                                "type": "array",
                                "items": {
                                    "type": "object",
                                    "additionalProperties": False,
                                    "properties": {
                                        "before": {"type": "string"},
                                        "after": {"type": "string"},
                                        "reason": {"type": "string"},
                                    },
                                    "required": [
                                        "before",
                                        "after",
                                        "reason",
                                    ],
                                },
                            },
                            "score": {
                                "type": "integer",
                                "minimum": 0,
                                "maximum": 100,
                            },
                        },
                        "required": [
                            "motivation_feedback",        
                            "experience_feedback",        
                            "collaboration_feedback",     
                            "aspiration_feedback",        
                            "rewrite_suggestions",         
                            "score", 
                        ],
                    },
                    {"type": "null"},
                ]
            },
        },
        "required": [
            "has_resume",
            "has_cover_letter",
            "resume",
            "cover_letter",
            "total_score",
            "score_breakdown",
            "competency_scores",
        ],
    },
}
