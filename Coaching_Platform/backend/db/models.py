#여기에 테이블 추가하면됨
#ERD와 연결하는 부분

from sqlalchemy import Column, Integer, String,ForeignKey, DateTime, Float, Boolean, Text,UniqueConstraint
from sqlalchemy.sql import func
from sqlalchemy.dialects.postgresql import JSONB, ARRAY
from backend.db.base import Base
from sqlalchemy.orm import relationship

# 사용자 정보 테이블 
class User(Base):
    __tablename__ = "users"

    # user_id PK
    user_id = Column(String(15), primary_key=True, index=True)
    # email 필수 unique 지정
    email = Column(String(255), unique=True, nullable=False, index=True)
    # 원문 password 저장 X
    hashed_password = Column(String(255), nullable=False)
    username = Column(String(50), nullable=True)
    major = Column(String(100), nullable=True)
    grade = Column(String(20), nullable=True)
    target_job = Column(String(100), nullable=True)
    experience_level = Column(String(50), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    question_sessions = relationship("QuestionSession", back_populates="user", cascade="all, delete-orphan")

#사용자의 이력서, 자기소개서
class Resume(Base):
    __tablename__ = "resumes"

    resume_id = Column(Integer, primary_key=True, index=True)  # SERIAL/IDENTITY
    user_id = Column(String(15), ForeignKey("users.user_id"), nullable=False, index=True)

    original_filename = Column(String(255), nullable=False)
    pdf_s3_key = Column(String(1024), nullable=False)
    target_job = Column(String, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

#이력서, 자소서 분석 결과
class ResumeAnalysis(Base):
    __tablename__ = "resume_analyses"

    analysis_id = Column(Integer, primary_key=True, index=True)
    resume_id = Column(Integer, ForeignKey("resumes.resume_id"), nullable=False, index=True)
    result_json = Column(JSONB, nullable=False)
    result_s3_key = Column(String(1024), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    
    total_score = Column(Integer, nullable=True)
    resume_score = Column(Integer, nullable=True)
    cover_letter_score = Column(Integer, nullable=True)
    technical_score = Column(Integer, nullable=True)
    passion_score = Column(Integer, nullable=True)
    communication_score = Column(Integer, nullable=True)
    collaboration_score = Column(Integer, nullable=True)
    problem_solving_score = Column(Integer, nullable=True)

    recommendations   = relationship("Recommendation", back_populates="analysis", cascade="all, delete-orphan")
    question_sessions = relationship("QuestionSession", back_populates="analysis")

    skills = relationship("AnalysisSkill", back_populates="analysis", cascade="all, delete-orphan")

class NcsQualification(Base):
    __tablename__ = "ncs_qualifications"

    id = Column(Integer, primary_key=True, autoincrement=True)
    ncs_code = Column(String(40), index=True)          # "1501020104_19v3" 형태
    ncs_code_numeric = Column(String(20), index=True)  # "1501020104" ← L11 ablt_unit 매핑용
    qualification_code = Column(String(20))
    qualification_name = Column(String(200))
    unit_type_code = Column(String(10), nullable=True)
    unit_type_name = Column(String(50), nullable=True)
    min_unit_hours = Column(Integer, default=0)
    total_hours = Column(Integer, default=0)
    mandatory_hours = Column(Integer, default=0)
    optional_hours = Column(Integer, default=0)
    basic_hours = Column(Integer, default=0)
    exam_org = Column(String(100), nullable=True)
    ncs_name = Column(String(200), nullable=True)
    version = Column(String(20), nullable=True)


##추천 테이블 - 분석 결과 기반으로 추천되는 자격증, 기술, 학습 계획 등을 저장
class Recommendation(Base):
    __tablename__ = "recommendations"

    rec_id           = Column(Integer, primary_key=True, index=True)
    analysis_id      = Column(Integer, ForeignKey("resume_analyses.analysis_id", ondelete="CASCADE"), nullable=False, index=True)
    type             = Column(String(20), nullable=False)       # 'skill' | 'certificate' | 'learning_plan'
    title            = Column(String(255), nullable=False)      #추천 제목
    reason           = Column(Text, nullable=True)              #추천 이유
    action           = Column(Text, nullable=True)          #추천 행동 (예: "OO 자격증 취득", "OO 기술 학습", "OO 교육 과정 수강")#
    cert_code        = Column(String(50), nullable=True)    #추천 자격증 이름
    ncs_units        = Column(JSONB, nullable=True)
    study_paths      = Column(JSONB, nullable=True)
    created_at       = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    analysis         = relationship("ResumeAnalysis", back_populates="recommendations")


##커리어 경로를 위한 희망직무의 스킬셋, 사용자의 추출 스킬셋, 부족한 스킬셋 
class AnalysisSkill(Base):
    __tablename__ = "analysis_skills"

    skill_id        = Column(Integer, primary_key=True, index=True)
    analysis_id     = Column(Integer, ForeignKey("resume_analyses.analysis_id", ondelete="CASCADE"), nullable=False, index=True)
    skill_category   = Column(String(50), nullable=False, index=True) #target_job or extracted or missing
    raw_skill_name = Column(String(255), nullable=False) #원문 스킬명   
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    analysis = relationship("ResumeAnalysis", back_populates="skills")

    __table_args__ = (
        UniqueConstraint("analysis_id", "skill_category", "raw_skill_name", name="uq_analysis_skill"),
    )


##질문 세션 - 질문 타입, 개수, 희망 직무 등 선택
class QuestionSession(Base):
    __tablename__ = "question_sessions"

    session_id      = Column(Integer, primary_key=True, index=True)
    user_id         = Column(String(15), ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False, index=True)
    analysis_id     = Column(Integer, ForeignKey("resume_analyses.analysis_id", ondelete="SET NULL"), nullable=True)
    target_job      = Column(String(255), nullable=True)
    question_types  = Column(ARRAY(String), nullable=True)      # ['technical', 'behavioral']
    question_count  = Column(Integer, nullable=False)
    pdf_s3_key      = Column(String(1024), nullable=True)
    created_at      = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    user            = relationship("User", back_populates="question_sessions")
    analysis        = relationship("ResumeAnalysis", back_populates="question_sessions")
    questions       = relationship("Question", back_populates="session", cascade="all, delete-orphan")
    session_feedback = relationship("SessionFeedback", back_populates="session", uselist=False, cascade="all, delete-orphan")

#질문 
class Question(Base):
    __tablename__ = "questions"

    question_id        = Column(Integer, primary_key=True, index=True)
    session_id         = Column(Integer, ForeignKey("question_sessions.session_id", ondelete="CASCADE"), nullable=False, index=True)
    question_type      = Column(String(30), nullable=True)      # 'technical' | 'behavioral' | 'follow_up'
    question_text      = Column(Text, nullable=False)
    is_saved           = Column(Boolean, default=False)         # 사용자가 저장했는지 여부
    order_num          = Column(Integer, nullable=True)         #GPT가 생성한 질문 순서
    created_at         = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    session            = relationship("QuestionSession", back_populates="questions")
    answers            = relationship("QuestionAnswer", back_populates="question", cascade="all, delete-orphan")
    feedback           = relationship("QuestionFeedback", back_populates="question", cascade="all, delete-orphan")


#질문별 피드백
class QuestionFeedback(Base):
    __tablename__ = "question_feedback"

    Qfeedback_id  = Column(Integer, primary_key=True, index=True)
    answer_id     = Column(Integer, ForeignKey("question_answers.answer_id", ondelete="CASCADE"), nullable=False)
    question_id   = Column(Integer, ForeignKey("questions.question_id", ondelete="CASCADE"), nullable=False)
    strength      = Column(Text, nullable=True)                 # 잘한 점
    weakness      = Column(Text, nullable=True)                 # 부족한 점
    suggestion    = Column(Text, nullable=True)                 # 개선 제안
    score         = Column(Float, nullable=True)                # 답변 점수
    created_at    = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    answer        = relationship("QuestionAnswer", back_populates="feedback")
    question      = relationship("Question", back_populates="feedback")

    #세션 전체 종합 피드백
class SessionFeedback(Base):
    __tablename__ = "session_feedback"

    session_feedback_id = Column(Integer, primary_key=True, index=True)
    session_id          = Column(Integer, ForeignKey("question_sessions.session_id", ondelete="CASCADE"), nullable=False, unique=True)
    total_score         = Column(Float, nullable=True)
    summary             = Column(Text, nullable=True)           # 전체 총평
    strength_summary    = Column(Text, nullable=True)           # 강점 요약
    weakness_summary    = Column(Text, nullable=True)           # 약점 요약
    recommendation      = Column(Text, nullable=True)           # 개선 권고
    created_at          = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    session             = relationship("QuestionSession", back_populates="session_feedback")

#질문 답변 
class QuestionAnswer(Base):
    __tablename__ = "question_answers"

    answer_id         = Column(Integer, primary_key=True, index=True)
    question_id       = Column(Integer, ForeignKey("questions.question_id", ondelete="CASCADE"), nullable=False, index=True)
    session_id        = Column(Integer, ForeignKey("question_sessions.session_id", ondelete="CASCADE"), nullable=False)
    answer_text       = Column(Text, nullable=True)             # STT 변환 텍스트
    audio_s3_key      = Column(String(1024), nullable=True)     # S3 음성 파일 경로
    created_at        = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    question          = relationship("Question", back_populates="answers")
    feedback          = relationship("QuestionFeedback", back_populates="answer", uselist=False, cascade="all, delete-orphan")
