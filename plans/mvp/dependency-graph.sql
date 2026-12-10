BEGIN TRANSACTION;
CREATE TABLE areas (
    id INTEGER PRIMARY KEY,
    label TEXT NOT NULL,
    color TEXT NOT NULL
);
INSERT INTO "areas" VALUES(0,'Repository format','#b8f4cd');
INSERT INTO "areas" VALUES(1,'Browser board','#a8d8ff');
INSERT INTO "areas" VALUES(2,'CLI','#f8d38b');
INSERT INTO "areas" VALUES(3,'Persistence','#dcc2f7');
INSERT INTO "areas" VALUES(4,'Configuration','#f7b9c9');
INSERT INTO "areas" VALUES(5,'Skill','#b8e7e1');
INSERT INTO "areas" VALUES(6,'Integration','#dfdfdf');
CREATE TABLE prerequisites (
    position INTEGER PRIMARY KEY,
    task TEXT NOT NULL REFERENCES tasks(id),
    prerequisite TEXT NOT NULL REFERENCES tasks(id),
    UNIQUE (task, prerequisite)
);
INSERT INTO "prerequisites" VALUES(1,'EP-03','EP-01');
INSERT INTO "prerequisites" VALUES(2,'EP-04','EP-01');
INSERT INTO "prerequisites" VALUES(3,'EP-05','EP-01');
INSERT INTO "prerequisites" VALUES(4,'EP-05','EP-02');
INSERT INTO "prerequisites" VALUES(5,'EP-06','EP-04');
INSERT INTO "prerequisites" VALUES(6,'EP-07','EP-02');
INSERT INTO "prerequisites" VALUES(7,'EP-07','EP-04');
INSERT INTO "prerequisites" VALUES(8,'EP-08','EP-03');
INSERT INTO "prerequisites" VALUES(9,'EP-09','EP-05');
INSERT INTO "prerequisites" VALUES(10,'EP-09','EP-06');
INSERT INTO "prerequisites" VALUES(11,'EP-09','EP-07');
INSERT INTO "prerequisites" VALUES(12,'EP-09','EP-08');
CREATE TABLE tasks (
    position INTEGER PRIMARY KEY,
    id TEXT UNIQUE NOT NULL,
    wave INTEGER NOT NULL REFERENCES waves(id),
    area INTEGER NOT NULL REFERENCES areas(id),
    scope TEXT NOT NULL CHECK (scope IN ('S', 'M', 'L')),
    title TEXT NOT NULL,
    criteria TEXT NOT NULL,
    notes TEXT NOT NULL,
    complete INTEGER NOT NULL CHECK (complete IN (0, 1))
);
INSERT INTO "tasks" VALUES(1,'EP-01',1,0,'M','Define and validate the JSON and Markdown plan format','Store task IDs, work areas, waves, prerequisites, and completion in plan.json. Store each task’s description, acceptance criteria, and notes in tasks/<id>.md. Reject duplicate IDs, missing task files, unknown prerequisite IDs, and prerequisites outside earlier waves.','Tasks are open or done. Derive readiness from prerequisite completion. Importing existing SQL plans is outside the MVP.',1);
INSERT INTO "tasks" VALUES(2,'EP-02',1,1,'M','Extract the current board into HTML, CSS, and JavaScript','Move the existing layout, styles, and browser behavior into separate HTML, CSS, and JavaScript files. Serve the extracted assets and preserve the default board’s appearance, selection, dependencies, task details, and completion interactions.','',1);
INSERT INTO "tasks" VALUES(3,'EP-03',2,2,'M','Initialize a repository plan from an approved outline','Convert a validated outline into the repository plan format with every task initially open. Invalid input leaves no partial plan, and initialization preserves existing plan files.','',1);
INSERT INTO "tasks" VALUES(4,'EP-04',2,3,'M','Read and update plans through the local service','Serve task metadata and Markdown details from the repository. Persist completion and edits through the local service so reopening the board restores the saved plan.','',1);
INSERT INTO "tasks" VALUES(5,'EP-05',2,4,'M','Load layout and CSS overrides and resolve agent assignments','Support repository-local layout templates and stylesheets while retaining the extracted browser behavior. Use the current board template and styles by default. Display effective agent assignments with task assignments taking precedence over work-area defaults.','Agent configuration records assignments. Agent launching is outside the MVP.',1);
INSERT INTO "tasks" VALUES(6,'EP-06',3,3,'M','Preserve independent updates and report conflicting edits','Preserve updates to different tasks from concurrent clients of the local service. When a save changes a field that another client changed from the same base version, report a conflict and retain the draft for review.','Revisit CRDTs if offline edits, merges across independent instances, or live editing of the same task text becomes a requirement.',0);
INSERT INTO "tasks" VALUES(7,'EP-07',3,1,'M','Connect the extracted board to task details and completion','Display Markdown task details, save open and done status from the board, and update readiness when prerequisites change. Refresh connected views as changes are saved.','',1);
INSERT INTO "tasks" VALUES(8,'EP-08',3,5,'S','Have the breakdown skill produce the initializer input','After plan approval, produce a structured outline accepted by the CLI, initialize the repository plan, and provide the command for opening the board.','',1);
INSERT INTO "tasks" VALUES(9,'EP-09',4,6,'S','Verify initialization, customization, and concurrent editing','Initialize a disposable repository from an approved outline. Verify the default board and repository overrides. Complete independent tasks in two sessions and confirm both updates persist. Verify a conflicting save retains the draft and completing prerequisites updates readiness. Reopen the board and inspect the Git diff for the saved changes.','',1);
CREATE TABLE waves (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL
);
INSERT INTO "waves" VALUES(1,'Format and asset extraction');
INSERT INTO "waves" VALUES(2,'Initialization and service');
INSERT INTO "waves" VALUES(3,'Progress and skill integration');
INSERT INTO "waves" VALUES(4,'End-to-end verification');
COMMIT;
