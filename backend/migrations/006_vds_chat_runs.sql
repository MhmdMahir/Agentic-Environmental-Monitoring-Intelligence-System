-- Training runs queued from a VDS chat: [{model_name, run_id}]. Status lives in MLflow.
ALTER TABLE vds_chat ADD COLUMN runs JSONB NOT NULL DEFAULT '[]';
