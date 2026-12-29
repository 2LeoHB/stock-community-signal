-- 수집한 글. 작성자 정보는 분석에 필요 없으므로 저장하지 않는다.
CREATE TABLE IF NOT EXISTS posts (
  id           BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
  source       VARCHAR(50)  NOT NULL COMMENT '커뮤니티 이름',
  external_id  VARCHAR(100) NOT NULL COMMENT '커뮤니티 안에서의 글 번호',
  stock_code   VARCHAR(20)  NULL     COMMENT '종목코드 (예: 005930)',
  title        VARCHAR(500) NOT NULL,
  body         MEDIUMTEXT   NULL,
  url          VARCHAR(1000) NULL,
  posted_at    DATETIME     NOT NULL COMMENT '작성 시각 (한국 시간)',
  collected_at TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE KEY uq_posts_source_external (source, external_id),
  KEY ix_posts_stock_posted (stock_code, posted_at)
) DEFAULT CHARSET = utf8mb4 COLLATE = utf8mb4_unicode_ci;

-- 긍정/부정 분류 결과. 분류 방식을 바꿔도 비교할 수 있게 model별로 저장한다.
CREATE TABLE IF NOT EXISTS post_sentiments (
  post_id     BIGINT UNSIGNED NOT NULL,
  model       VARCHAR(100) NOT NULL COMMENT '분류 방식 이름',
  label       ENUM('positive', 'neutral', 'negative') NOT NULL,
  score       DECIMAL(5, 4) NOT NULL COMMENT '-1(부정) ~ 1(긍정)',
  analyzed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (post_id, model),
  CONSTRAINT fk_sentiments_post FOREIGN KEY (post_id) REFERENCES posts (id) ON DELETE CASCADE
) DEFAULT CHARSET = utf8mb4 COLLATE = utf8mb4_unicode_ci;
