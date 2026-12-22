-- 本地演示数据。所有初始密码均为 123456，账号首次登录后必须改密。
-- 使用固定的 bcrypt(123456) 哈希，避免每次执行生成不同演示数据。
USE new_media_platform;

INSERT IGNORE INTO role (role_code, role_name, permission_json) VALUES
  ('student', '学生', JSON_OBJECT('scope', 'self')),
  ('teacher', '教师（管理员）', JSON_OBJECT('scope', 'all_admin'));

INSERT IGNORE INTO admin_user
  (username, password_hash, real_name, role_id, status, password_changed, password_complexity_ok)
SELECT
  'teacher',
  '$2b$12$vpk18/4ODvlyeCltLwjlS.hDQYsxkKlFa6jPQH5ov6rpsKONfzEy2',
  '课程教师（管理员）',
  id,
  1,
  0,
  0
FROM role
WHERE role_code = 'teacher';

INSERT IGNORE INTO user
  (student_id, name, password_hash, password_changed, password_complexity_ok,
   major, class_name, status)
VALUES
  ('20260001', '张同学',
   '$2b$12$vpk18/4ODvlyeCltLwjlS.hDQYsxkKlFa6jPQH5ov6rpsKONfzEy2', 0, 0,
   '广播电视编导', '编导2401', 1),
  ('20260002', '李同学',
   '$2b$12$vpk18/4ODvlyeCltLwjlS.hDQYsxkKlFa6jPQH5ov6rpsKONfzEy2', 0, 0,
   '广播电视编导', '编导2401', 1),
  ('20260003', '王同学',
   '$2b$12$vpk18/4ODvlyeCltLwjlS.hDQYsxkKlFa6jPQH5ov6rpsKONfzEy2', 0, 0,
   '网络与新媒体', '网新2401', 1);

INSERT IGNORE INTO course
  (course_code, course_name, description, teacher_id, major, grade, class_scope, status)
SELECT
  'NEWMEDIA101',
  '新媒体概论',
  '新媒体概论 AI 实训演示课程',
  id,
  '广播电视编导',
  '2024',
  JSON_ARRAY('编导2401', '网新2401'),
  1
FROM admin_user
WHERE username = 'teacher';

INSERT IGNORE INTO course_chapter
  (course_id, chapter_no, title, description, status)
SELECT id, 1, '媒介与社会', '媒介环境、传播机制与基础概念', 1
FROM course WHERE course_code = 'NEWMEDIA101';

INSERT INTO question
  (course_id, stem, question_type, default_score, answer, analysis, version, status)
SELECT id, '算法推荐可能带来哪些信息传播影响？', 'essay', 20,
       '观点完整、能分析效率与风险即可（教师演示参考答案）。',
       '考察媒介机制认知与伦理意识。', 1, 1
FROM course
WHERE course_code = 'NEWMEDIA101'
  AND NOT EXISTS (
    SELECT 1 FROM question
    WHERE question.course_id = course.id
      AND question.stem = '算法推荐可能带来哪些信息传播影响？'
  );

INSERT IGNORE INTO ai_config (config_key, status, config_version)
VALUES ('default', 'inactive', 1);
