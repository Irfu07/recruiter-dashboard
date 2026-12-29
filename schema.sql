PRAGMA foreign_keys=ON;
CREATE TABLE stage(status TEXT PRIMARY KEY NOT NULL,candidate_view TEXT NOT NULL,recruiter_view TEXT NOT NULL);
INSERT INTO stage VALUES
 ('open','Application received','Ready for review'),
 ('pending','Under review','Decision pending'),
 ('closed','Application closed','Review complete or withdrawn');
CREATE TABLE permission(
 source TEXT NOT NULL REFERENCES stage,
 actor TEXT NOT NULL CHECK(actor IN ('candidate','recruiter')),
 action TEXT NOT NULL,
 target TEXT NOT NULL REFERENCES stage,
 PRIMARY KEY(source,actor,action), CHECK(source<>target)
);
INSERT INTO permission VALUES
 ('open','candidate','Withdraw','closed'),
 ('open','recruiter','Start review','pending'),
 ('pending','candidate','Withdraw','closed'),
 ('pending','recruiter','Finish review','closed');
CREATE TABLE application(
 application_id TEXT PRIMARY KEY NOT NULL CHECK(length(trim(application_id))>0),
 role TEXT NOT NULL CHECK(role IN ('owner','agent','requester')),
 status TEXT NOT NULL REFERENCES stage,
 submitted_date TEXT NOT NULL CHECK(length(trim(submitted_date))>0),
 reviewer_role TEXT NOT NULL CHECK(reviewer_role IN ('recruiter','viewer'))
);
CREATE TABLE history(
 event_id INTEGER PRIMARY KEY,
 application_id TEXT NOT NULL REFERENCES application,
 source TEXT NOT NULL,
 actor TEXT NOT NULL,
 action TEXT NOT NULL,
 FOREIGN KEY(source,actor,action) REFERENCES permission
);
CREATE TRIGGER guard BEFORE INSERT ON history BEGIN
 SELECT CASE WHEN NOT EXISTS(
 SELECT 1 FROM application a JOIN permission p ON p.source=a.status
 WHERE a.application_id=NEW.application_id AND a.status=NEW.source
 AND (NEW.actor='candidate' OR a.reviewer_role=NEW.actor)
 AND p.actor=NEW.actor AND p.action=NEW.action)
 THEN RAISE(ABORT,'transition denied') END;
END;
CREATE TRIGGER advance AFTER INSERT ON history BEGIN
 UPDATE application SET status=(SELECT target FROM permission
 WHERE source=NEW.source AND actor=NEW.actor AND action=NEW.action)
 WHERE application_id=NEW.application_id;
END;
