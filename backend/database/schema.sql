-- 小新平台 V3.1 / MySQL 8 / InnoDB / utf8mb4
-- 本脚本只创建缺失对象，不执行 DROP，避免误删现有教学数据。
-- 物理表共 32 张，顺序按外键依赖排列。

CREATE DATABASE IF NOT EXISTS new_media_platform
  CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
USE new_media_platform;

CREATE TABLE IF NOT EXISTS role (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  role_code VARCHAR(32) NOT NULL,
  role_name VARCHAR(64) NOT NULL,
  permission_json JSON NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uk_role_code (role_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS user (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  student_id VARCHAR(32) NOT NULL,
  name VARCHAR(64) NOT NULL,
  password_hash CHAR(60) NOT NULL,
  password_changed TINYINT(1) NOT NULL DEFAULT 0,
  password_complexity_ok TINYINT(1) NOT NULL DEFAULT 0,
  major VARCHAR(64) NOT NULL,
  class_name VARCHAR(64) NOT NULL,
  avatar_url VARCHAR(255) NULL,
  status TINYINT NOT NULL DEFAULT 1,
  is_deleted TINYINT(1) NOT NULL DEFAULT 0,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uk_student_id (student_id),
  KEY idx_class (major, class_name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS admin_user (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  username VARCHAR(64) NOT NULL,
  password_hash CHAR(60) NOT NULL,
  real_name VARCHAR(64) NULL,
  role_id BIGINT UNSIGNED NOT NULL,
  status TINYINT NOT NULL DEFAULT 1,
  password_changed TINYINT(1) NOT NULL DEFAULT 0,
  password_complexity_ok TINYINT(1) NOT NULL DEFAULT 0,
  is_deleted TINYINT(1) NOT NULL DEFAULT 0,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uk_admin_username (username),
  KEY idx_admin_role (role_id),
  CONSTRAINT fk_admin_role FOREIGN KEY (role_id) REFERENCES role (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS password_reset_request (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  student_id VARCHAR(32) NOT NULL,
  name VARCHAR(64) NOT NULL,
  class_name VARCHAR(64) NOT NULL,
  user_id BIGINT UNSIGNED NULL,
  status VARCHAR(16) NOT NULL DEFAULT 'pending',
  handled_by BIGINT UNSIGNED NULL,
  handled_at DATETIME NULL,
  handle_note VARCHAR(255) NULL,
  request_ip_hash CHAR(64) NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY idx_status_time (status, created_at),
  KEY idx_reset_user (user_id),
  KEY idx_reset_handler (handled_by),
  CONSTRAINT fk_reset_user FOREIGN KEY (user_id) REFERENCES user (id),
  CONSTRAINT fk_reset_handler FOREIGN KEY (handled_by) REFERENCES admin_user (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS ai_config (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  config_key VARCHAR(32) NOT NULL,
  api_key_ciphertext TEXT NULL,
  base_url VARCHAR(512) NULL,
  model_name VARCHAR(128) NULL,
  status VARCHAR(16) NOT NULL DEFAULT 'inactive',
  config_version INT NOT NULL DEFAULT 1,
  tested_at DATETIME NULL,
  updated_by BIGINT UNSIGNED NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uk_ai_config_key (config_key),
  KEY idx_ai_config_updater (updated_by),
  CONSTRAINT fk_ai_config_updater FOREIGN KEY (updated_by) REFERENCES admin_user (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS skill_config (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  skill_name VARCHAR(64) NOT NULL,
  version INT NOT NULL,
  file_path VARCHAR(512) NOT NULL,
  rubric_version VARCHAR(64) NOT NULL,
  checksum CHAR(64) NOT NULL,
  content TEXT NOT NULL,
  is_active TINYINT(1) NOT NULL DEFAULT 0,
  updated_by BIGINT UNSIGNED NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uk_skill_version (skill_name, version),
  KEY idx_skill_active (skill_name, is_active),
  KEY idx_skill_updater (updated_by),
  CONSTRAINT fk_skill_updater FOREIGN KEY (updated_by) REFERENCES admin_user (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS operation_log (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  operator_id VARCHAR(64) NULL,
  operator_role VARCHAR(16) NOT NULL,
  action VARCHAR(64) NOT NULL,
  target_type VARCHAR(64) NULL,
  target_id VARCHAR(64) NULL,
  detail_json JSON NULL,
  request_id VARCHAR(128) NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY idx_operator_time (operator_id, created_at),
  KEY idx_operation_request (request_id),
  KEY idx_operation_action_time (action, created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS course (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  course_code VARCHAR(32) NOT NULL,
  course_name VARCHAR(128) NOT NULL,
  description TEXT NULL,
  teacher_id BIGINT UNSIGNED NOT NULL,
  major VARCHAR(64) NOT NULL,
  grade VARCHAR(32) NULL,
  class_scope JSON NULL,
  status TINYINT NOT NULL DEFAULT 1,
  is_deleted TINYINT(1) NOT NULL DEFAULT 0,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uk_course_code (course_code),
  KEY idx_course_teacher (teacher_id),
  CONSTRAINT fk_course_teacher FOREIGN KEY (teacher_id) REFERENCES admin_user (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS course_chapter (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  course_id BIGINT UNSIGNED NOT NULL,
  chapter_no INT NOT NULL,
  title VARCHAR(128) NOT NULL,
  description TEXT NULL,
  status INT NOT NULL DEFAULT 1,
  is_deleted TINYINT(1) NOT NULL DEFAULT 0,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY idx_chapter_course (course_id),
  CONSTRAINT fk_chapter_course FOREIGN KEY (course_id) REFERENCES course (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS file_meta (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  biz_type VARCHAR(32) NOT NULL,
  biz_ref_type VARCHAR(32) NOT NULL,
  biz_ref_id BIGINT UNSIGNED NOT NULL,
  original_name VARCHAR(255) NOT NULL,
  stored_path VARCHAR(512) NOT NULL,
  mime_type VARCHAR(128) NOT NULL,
  size_bytes BIGINT NOT NULL,
  uploaded_by BIGINT UNSIGNED NOT NULL,
  is_deleted TINYINT(1) NOT NULL DEFAULT 0,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY idx_biz_ref (biz_ref_type, biz_ref_id),
  KEY idx_file_uploader (uploaded_by)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS course_material (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  chapter_id BIGINT UNSIGNED NOT NULL,
  title VARCHAR(128) NOT NULL,
  description TEXT NULL,
  file_id BIGINT UNSIGNED NULL,
  visible_scope JSON NULL,
  published_at DATETIME NULL,
  status INT NOT NULL DEFAULT 0,
  is_deleted TINYINT(1) NOT NULL DEFAULT 0,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY idx_material_chapter (chapter_id),
  KEY idx_material_file (file_id),
  CONSTRAINT fk_material_chapter FOREIGN KEY (chapter_id) REFERENCES course_chapter (id),
  CONSTRAINT fk_material_file FOREIGN KEY (file_id) REFERENCES file_meta (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS question (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  course_id BIGINT UNSIGNED NOT NULL,
  stem TEXT NOT NULL,
  question_type VARCHAR(24) NOT NULL,
  default_score DECIMAL(5,2) NOT NULL DEFAULT 0,
  answer TEXT NULL,
  analysis TEXT NULL,
  version INT NOT NULL DEFAULT 1,
  status INT NOT NULL DEFAULT 1,
  is_deleted TINYINT(1) NOT NULL DEFAULT 0,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY idx_question_course (course_id),
  CONSTRAINT fk_question_course FOREIGN KEY (course_id) REFERENCES course (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS question_option (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  question_id BIGINT UNSIGNED NOT NULL,
  option_key VARCHAR(16) NOT NULL,
  option_text VARCHAR(512) NOT NULL,
  is_correct TINYINT(1) NOT NULL DEFAULT 0,
  sort_order INT NOT NULL DEFAULT 1,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uk_question_option (question_id, option_key),
  CONSTRAINT fk_option_question FOREIGN KEY (question_id) REFERENCES question (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS assessment (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  course_id BIGINT UNSIGNED NOT NULL,
  title VARCHAR(128) NOT NULL,
  description TEXT NULL,
  file_id BIGINT UNSIGNED NULL,
  class_scope JSON NULL,
  start_at DATETIME NULL,
  end_at DATETIME NULL,
  max_submit_count INT NOT NULL DEFAULT 1,
  status INT NOT NULL DEFAULT 0,
  is_deleted TINYINT(1) NOT NULL DEFAULT 0,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY idx_assessment_course (course_id),
  KEY idx_assessment_file (file_id),
  CONSTRAINT fk_assessment_course FOREIGN KEY (course_id) REFERENCES course (id),
  CONSTRAINT fk_assessment_file FOREIGN KEY (file_id) REFERENCES file_meta (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS assessment_question (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  assessment_id BIGINT UNSIGNED NOT NULL,
  question_id BIGINT UNSIGNED NOT NULL,
  question_order INT NOT NULL,
  score DECIMAL(5,2) NOT NULL DEFAULT 0,
  question_snapshot JSON NOT NULL,
  question_version INT NOT NULL DEFAULT 1,
  weight DECIMAL(5,4) NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uk_assess_question (assessment_id, question_id),
  KEY idx_assessment_order (assessment_id, question_order),
  KEY idx_assessment_question_ref (question_id),
  CONSTRAINT fk_assess_question_assessment FOREIGN KEY (assessment_id) REFERENCES assessment (id),
  CONSTRAINT fk_assess_question_question FOREIGN KEY (question_id) REFERENCES question (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS assessment_submission (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  assessment_id BIGINT UNSIGNED NOT NULL,
  user_id BIGINT UNSIGNED NOT NULL,
  submit_count INT NOT NULL DEFAULT 1,
  objective_answers JSON NULL,
  file_id BIGINT UNSIGNED NULL,
  status VARCHAR(24) NOT NULL DEFAULT 'submitted',
  submitted_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  is_deleted TINYINT(1) NOT NULL DEFAULT 0,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uk_assessment_submit (assessment_id, user_id, submit_count),
  KEY idx_submission_user (user_id),
  KEY idx_submission_file (file_id),
  CONSTRAINT fk_submission_assessment FOREIGN KEY (assessment_id) REFERENCES assessment (id),
  CONSTRAINT fk_submission_user FOREIGN KEY (user_id) REFERENCES user (id),
  CONSTRAINT fk_submission_file FOREIGN KEY (file_id) REFERENCES file_meta (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS assessment_grade (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  assessment_id BIGINT UNSIGNED NOT NULL,
  submission_id BIGINT UNSIGNED NOT NULL,
  user_id BIGINT UNSIGNED NOT NULL,
  score DECIMAL(6,2) NOT NULL,
  max_score DECIMAL(6,2) NOT NULL DEFAULT 100,
  weight DECIMAL(5,4) NULL,
  feedback TEXT NULL,
  published TINYINT(1) NOT NULL DEFAULT 0,
  graded_by BIGINT UNSIGNED NULL,
  graded_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY idx_publish (submission_id, published),
  KEY idx_grade_user (user_id),
  KEY idx_grade_assessment (assessment_id),
  KEY idx_grade_by (graded_by),
  CONSTRAINT fk_grade_assessment FOREIGN KEY (assessment_id) REFERENCES assessment (id),
  CONSTRAINT fk_grade_submission FOREIGN KEY (submission_id) REFERENCES assessment_submission (id),
  CONSTRAINT fk_grade_user FOREIGN KEY (user_id) REFERENCES user (id),
  CONSTRAINT fk_grade_by FOREIGN KEY (graded_by) REFERENCES admin_user (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS ai_conversation (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  user_id BIGINT UNSIGNED NOT NULL,
  title VARCHAR(128) NOT NULL DEFAULT '新会话',
  last_message_at DATETIME NULL,
  message_count INT NOT NULL DEFAULT 0,
  is_deleted TINYINT(1) NOT NULL DEFAULT 0,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY idx_user_time (user_id, last_message_at DESC),
  CONSTRAINT fk_conversation_user FOREIGN KEY (user_id) REFERENCES user (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS ai_message (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  conversation_id BIGINT UNSIGNED NOT NULL,
  user_id BIGINT UNSIGNED NOT NULL,
  request_id CHAR(36) NOT NULL,
  role VARCHAR(16) NOT NULL,
  content TEXT NULL,
  status VARCHAR(16) NOT NULL DEFAULT 'success',
  error_type VARCHAR(32) NULL,
  retry_of BIGINT UNSIGNED NULL,
  token_usage INT NULL,
  is_deleted TINYINT(1) NOT NULL DEFAULT 0,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uk_request (user_id, request_id, role),
  KEY idx_conv_time (conversation_id, created_at),
  KEY idx_message_retry_of (retry_of),
  CONSTRAINT fk_message_conversation FOREIGN KEY (conversation_id) REFERENCES ai_conversation (id),
  CONSTRAINT fk_message_user FOREIGN KEY (user_id) REFERENCES user (id),
  CONSTRAINT fk_message_retry FOREIGN KEY (retry_of) REFERENCES ai_message (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS user_portrait (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  user_id BIGINT UNSIGNED NOT NULL,
  version INT NOT NULL DEFAULT 1,
  rubric_version VARCHAR(64) NOT NULL DEFAULT 'rubric-default',
  dimensions JSON NOT NULL,
  overall_status VARCHAR(32) NOT NULL DEFAULT 'insufficient',
  evidence_count INT NOT NULL DEFAULT 0,
  reviewed_by BIGINT UNSIGNED NULL,
  reviewed_at DATETIME NULL,
  is_deleted TINYINT(1) NOT NULL DEFAULT 0,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uk_portrait_user (user_id),
  KEY idx_portrait_reviewer (reviewed_by),
  CONSTRAINT fk_portrait_user FOREIGN KEY (user_id) REFERENCES user (id),
  CONSTRAINT fk_portrait_reviewer FOREIGN KEY (reviewed_by) REFERENCES admin_user (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS portrait_evidence (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  portrait_id BIGINT UNSIGNED NOT NULL,
  user_id BIGINT UNSIGNED NOT NULL,
  dimension_key VARCHAR(48) NOT NULL,
  conversation_id BIGINT UNSIGNED NOT NULL,
  message_id BIGINT UNSIGNED NOT NULL,
  summary TEXT NOT NULL,
  anchor_level VARCHAR(8) NOT NULL,
  observed_at DATETIME NOT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY idx_portrait_dim (portrait_id, dimension_key),
  KEY idx_message (message_id),
  KEY idx_evidence_user (user_id),
  KEY idx_evidence_conversation (conversation_id),
  CONSTRAINT fk_evidence_portrait FOREIGN KEY (portrait_id) REFERENCES user_portrait (id),
  CONSTRAINT fk_evidence_user FOREIGN KEY (user_id) REFERENCES user (id),
  CONSTRAINT fk_evidence_conversation FOREIGN KEY (conversation_id) REFERENCES ai_conversation (id),
  CONSTRAINT fk_evidence_message FOREIGN KEY (message_id) REFERENCES ai_message (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS portrait_history (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  user_id BIGINT UNSIGNED NOT NULL,
  version INT NOT NULL,
  snapshot JSON NOT NULL,
  change_note VARCHAR(255) NULL,
  corrected_by BIGINT UNSIGNED NULL,
  reviewed_by BIGINT UNSIGNED NULL,
  reviewed_at DATETIME NULL,
  sanitized TINYINT(1) NOT NULL DEFAULT 0,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uk_portrait_version (user_id, version),
  KEY idx_user_version (user_id, version DESC),
  KEY idx_history_reviewer (reviewed_by),
  KEY idx_history_corrector (corrected_by),
  CONSTRAINT fk_history_user FOREIGN KEY (user_id) REFERENCES user (id),
  CONSTRAINT fk_history_reviewer FOREIGN KEY (reviewed_by) REFERENCES admin_user (id),
  CONSTRAINT fk_history_corrector FOREIGN KEY (corrected_by) REFERENCES admin_user (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS draft_snapshot (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  biz_type VARCHAR(32) NOT NULL,
  biz_id BIGINT UNSIGNED NOT NULL,
  editor_id BIGINT UNSIGNED NOT NULL,
  editor_role VARCHAR(16) NOT NULL,
  client_version INT NOT NULL DEFAULT 1,
  content TEXT NULL,
  file_ids JSON NULL,
  text_length INT NOT NULL DEFAULT 0,
  saved_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uk_biz_editor (biz_type, biz_id, editor_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS creation_task (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  course_id BIGINT UNSIGNED NOT NULL,
  title VARCHAR(128) NOT NULL,
  requirement TEXT NOT NULL,
  start_at DATETIME NULL,
  end_at DATETIME NULL,
  allowed_formats JSON NULL,
  max_file_mb INT NOT NULL DEFAULT 50,
  max_submit_count INT NOT NULL DEFAULT 3,
  ai_assist_enabled TINYINT(1) NOT NULL DEFAULT 0,
  in_review TINYINT(1) NOT NULL DEFAULT 0,
  class_scope JSON NULL,
  status VARCHAR(24) NOT NULL DEFAULT 'published',
  is_deleted TINYINT(1) NOT NULL DEFAULT 0,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY idx_creation_task_course (course_id),
  CONSTRAINT fk_creation_task_course FOREIGN KEY (course_id) REFERENCES course (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS creation_work (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  task_id BIGINT UNSIGNED NOT NULL,
  user_id BIGINT UNSIGNED NOT NULL,
  title VARCHAR(128) NOT NULL,
  current_version_id BIGINT UNSIGNED NULL,
  latest_draft_id BIGINT UNSIGNED NULL,
  submit_count INT NOT NULL DEFAULT 0,
  status VARCHAR(24) NOT NULL DEFAULT 'draft',
  teacher_feedback TEXT NULL,
  is_deleted TINYINT(1) NOT NULL DEFAULT 0,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uk_task_user (task_id, user_id),
  KEY idx_task_user (task_id, user_id),
  KEY idx_work_user (user_id),
  KEY idx_work_current_version (current_version_id),
  KEY idx_work_latest_draft (latest_draft_id),
  CONSTRAINT fk_work_task FOREIGN KEY (task_id) REFERENCES creation_task (id),
  CONSTRAINT fk_work_user FOREIGN KEY (user_id) REFERENCES user (id),
  CONSTRAINT fk_work_latest_draft FOREIGN KEY (latest_draft_id) REFERENCES draft_snapshot (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS creation_work_version (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  work_id BIGINT UNSIGNED NOT NULL,
  version_no INT NOT NULL,
  title VARCHAR(128) NOT NULL,
  content TEXT NULL,
  file_id BIGINT UNSIGNED NULL,
  ai_declared TINYINT(1) NOT NULL DEFAULT 0,
  content_hash CHAR(64) NULL,
  submitted_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uk_work_version (work_id, version_no),
  KEY idx_work_version (work_id, version_no DESC),
  KEY idx_work_version_file (file_id),
  CONSTRAINT fk_work_version_work FOREIGN KEY (work_id) REFERENCES creation_work (id),
  CONSTRAINT fk_work_version_file FOREIGN KEY (file_id) REFERENCES file_meta (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- 循环引用在版本表建立后补外键，避免 CREATE TABLE 顺序问题。
-- information_schema 判断使脚本可重复执行，不会因约束已存在而失败。
SET @fk_current_version_exists = (
  SELECT COUNT(*) FROM information_schema.REFERENTIAL_CONSTRAINTS
  WHERE CONSTRAINT_SCHEMA = DATABASE()
    AND CONSTRAINT_NAME = 'fk_work_current_version'
);
SET @fk_current_version_sql = IF(
  @fk_current_version_exists = 0,
  'ALTER TABLE creation_work ADD CONSTRAINT fk_work_current_version FOREIGN KEY (current_version_id) REFERENCES creation_work_version (id)',
  'SELECT 1'
);
PREPARE fk_current_version_stmt FROM @fk_current_version_sql;
EXECUTE fk_current_version_stmt;
DEALLOCATE PREPARE fk_current_version_stmt;

CREATE TABLE IF NOT EXISTS creation_ai_assist_log (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  work_id BIGINT UNSIGNED NOT NULL,
  work_version_id BIGINT UNSIGNED NULL,
  user_id BIGINT UNSIGNED NOT NULL,
  assist_type VARCHAR(32) NOT NULL,
  request_id CHAR(36) NOT NULL,
  assist_count INT NOT NULL DEFAULT 1,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY idx_assist_work (work_id),
  KEY idx_assist_version (work_version_id),
  KEY idx_assist_user (user_id),
  CONSTRAINT fk_assist_work FOREIGN KEY (work_id) REFERENCES creation_work (id),
  CONSTRAINT fk_assist_version FOREIGN KEY (work_version_id) REFERENCES creation_work_version (id),
  CONSTRAINT fk_assist_user FOREIGN KEY (user_id) REFERENCES user (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS peer_review_task (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  creation_task_id BIGINT UNSIGNED NOT NULL,
  title VARCHAR(128) NOT NULL,
  anonymous TINYINT(1) NOT NULL DEFAULT 1,
  assign_mode VARCHAR(16) NOT NULL DEFAULT 'class',
  reviews_per_student INT NOT NULL DEFAULT 3,
  min_reviews_per_work INT NOT NULL DEFAULT 1,
  dimensions JSON NOT NULL,
  comment_min_length INT NOT NULL DEFAULT 15,
  start_at DATETIME NULL,
  end_at DATETIME NULL,
  published TINYINT(1) NOT NULL DEFAULT 0,
  status VARCHAR(24) NOT NULL DEFAULT 'draft',
  is_deleted TINYINT(1) NOT NULL DEFAULT 0,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY idx_review_creation_task (creation_task_id),
  CONSTRAINT fk_review_creation_task FOREIGN KEY (creation_task_id) REFERENCES creation_task (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS peer_review_assignment (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  review_task_id BIGINT UNSIGNED NOT NULL,
  reviewer_id BIGINT UNSIGNED NOT NULL,
  work_id BIGINT UNSIGNED NOT NULL,
  work_version_id BIGINT UNSIGNED NOT NULL,
  status VARCHAR(24) NOT NULL DEFAULT 'pending',
  deadline DATETIME NULL,
  is_deleted TINYINT(1) NOT NULL DEFAULT 0,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uk_review_assignment (review_task_id, reviewer_id, work_id),
  KEY idx_task_reviewer (review_task_id, reviewer_id),
  KEY idx_assignment_work (work_id),
  KEY idx_assignment_version (work_version_id),
  CONSTRAINT fk_assignment_task FOREIGN KEY (review_task_id) REFERENCES peer_review_task (id),
  CONSTRAINT fk_assignment_reviewer FOREIGN KEY (reviewer_id) REFERENCES user (id),
  CONSTRAINT fk_assignment_work FOREIGN KEY (work_id) REFERENCES creation_work (id),
  CONSTRAINT fk_assignment_version FOREIGN KEY (work_version_id) REFERENCES creation_work_version (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS peer_review_score (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  assignment_id BIGINT UNSIGNED NOT NULL,
  review_task_id BIGINT UNSIGNED NOT NULL,
  work_id BIGINT UNSIGNED NOT NULL,
  reviewer_id BIGINT UNSIGNED NULL,
  scores JSON NOT NULL,
  comment TEXT NOT NULL,
  weighted_avg DECIMAL(4,2) NULL,
  appeal_status VARCHAR(24) NOT NULL DEFAULT 'none',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uk_review_assignment_score (assignment_id),
  KEY idx_task_work (review_task_id, work_id),
  KEY idx_score_work (work_id),
  KEY idx_score_reviewer (reviewer_id),
  CONSTRAINT fk_score_assignment FOREIGN KEY (assignment_id) REFERENCES peer_review_assignment (id),
  CONSTRAINT fk_score_task FOREIGN KEY (review_task_id) REFERENCES peer_review_task (id),
  CONSTRAINT fk_score_work FOREIGN KEY (work_id) REFERENCES creation_work (id),
  CONSTRAINT fk_score_reviewer FOREIGN KEY (reviewer_id) REFERENCES user (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS peer_review_appeal (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  score_id BIGINT UNSIGNED NOT NULL,
  review_task_id BIGINT UNSIGNED NOT NULL,
  work_id BIGINT UNSIGNED NOT NULL,
  appellant_id BIGINT UNSIGNED NOT NULL,
  appeal_reason VARCHAR(512) NOT NULL,
  status VARCHAR(24) NOT NULL DEFAULT 'pending',
  handle_comment VARCHAR(512) NULL,
  handled_by BIGINT UNSIGNED NULL,
  handled_at DATETIME NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uk_score_appellant (score_id, appellant_id),
  KEY idx_task_status (review_task_id, status),
  KEY idx_appeal_work (work_id),
  KEY idx_appeal_appellant (appellant_id),
  KEY idx_appeal_handler (handled_by),
  CONSTRAINT fk_appeal_score FOREIGN KEY (score_id) REFERENCES peer_review_score (id),
  CONSTRAINT fk_appeal_task FOREIGN KEY (review_task_id) REFERENCES peer_review_task (id),
  CONSTRAINT fk_appeal_work FOREIGN KEY (work_id) REFERENCES creation_work (id),
  CONSTRAINT fk_appeal_appellant FOREIGN KEY (appellant_id) REFERENCES user (id),
  CONSTRAINT fk_appeal_handler FOREIGN KEY (handled_by) REFERENCES admin_user (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS async_task (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  task_type VARCHAR(48) NOT NULL,
  payload JSON NOT NULL,
  idem_key VARCHAR(128) NOT NULL,
  status VARCHAR(16) NOT NULL DEFAULT 'pending',
  retry_count INT NOT NULL DEFAULT 0,
  max_retry INT NOT NULL DEFAULT 3,
  worker_id VARCHAR(64) NULL,
  lease_until DATETIME NULL,
  last_error VARCHAR(512) NULL,
  run_after DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uk_idem (idem_key),
  KEY idx_claim (status, run_after, lease_until)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
