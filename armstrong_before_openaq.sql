--
-- PostgreSQL database dump
--

\restrict orZrsyQV5NoouUewL2nIVVeyeJaxr8YOyweTG54JF14c6Ctrab2VRCqzfJVJaJ7

-- Dumped from database version 17.11 (Debian 17.11-1.pgdg13+2)
-- Dumped by pg_dump version 17.11 (Debian 17.11-1.pgdg13+2)

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET transaction_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: chat_session; Type: TABLE; Schema: public; Owner: admin
--

CREATE TABLE public.chat_session (
    session_id integer NOT NULL,
    conversation_id integer NOT NULL,
    message_id integer,
    started_at timestamp with time zone DEFAULT now() NOT NULL,
    ended_at timestamp with time zone,
    status text DEFAULT 'active'::text NOT NULL,
    total_tokens integer DEFAULT 0 NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


ALTER TABLE public.chat_session OWNER TO admin;

--
-- Name: chat_session_session_id_seq; Type: SEQUENCE; Schema: public; Owner: admin
--

ALTER TABLE public.chat_session ALTER COLUMN session_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.chat_session_session_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: company; Type: TABLE; Schema: public; Owner: admin
--

CREATE TABLE public.company (
    company_id integer NOT NULL,
    company_name text NOT NULL,
    company_email text,
    company_phone text,
    address text,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    casdoor_org text
);


ALTER TABLE public.company OWNER TO admin;

--
-- Name: company_company_id_seq; Type: SEQUENCE; Schema: public; Owner: admin
--

ALTER TABLE public.company ALTER COLUMN company_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.company_company_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: conversation; Type: TABLE; Schema: public; Owner: admin
--

CREATE TABLE public.conversation (
    conversation_id integer NOT NULL,
    user_id integer NOT NULL,
    model_id integer,
    conversation_title text,
    conversation_type text,
    started_at timestamp with time zone DEFAULT now() NOT NULL,
    last_activity timestamp with time zone DEFAULT now() NOT NULL
);


ALTER TABLE public.conversation OWNER TO admin;

--
-- Name: conversation_conversation_id_seq; Type: SEQUENCE; Schema: public; Owner: admin
--

ALTER TABLE public.conversation ALTER COLUMN conversation_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.conversation_conversation_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: dashboard; Type: TABLE; Schema: public; Owner: admin
--

CREATE TABLE public.dashboard (
    dashboard_id integer NOT NULL,
    user_id integer NOT NULL,
    dashboard_name text NOT NULL,
    description text,
    configuration jsonb,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);


ALTER TABLE public.dashboard OWNER TO admin;

--
-- Name: dashboard_dashboard_id_seq; Type: SEQUENCE; Schema: public; Owner: admin
--

ALTER TABLE public.dashboard ALTER COLUMN dashboard_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.dashboard_dashboard_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: device; Type: TABLE; Schema: public; Owner: admin
--

CREATE TABLE public.device (
    device_id integer NOT NULL,
    location_id integer NOT NULL,
    device_name text NOT NULL,
    serial_no text,
    device_type text,
    status text DEFAULT 'active'::text NOT NULL,
    firmware_version text,
    installation_date timestamp with time zone,
    last_seen timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


ALTER TABLE public.device OWNER TO admin;

--
-- Name: device_device_id_seq; Type: SEQUENCE; Schema: public; Owner: admin
--

ALTER TABLE public.device ALTER COLUMN device_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.device_device_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: document; Type: TABLE; Schema: public; Owner: admin
--

CREATE TABLE public.document (
    document_id integer NOT NULL,
    company_id integer NOT NULL,
    uploaded_by integer NOT NULL,
    document_name text NOT NULL,
    document_type text,
    file_path text,
    content text,
    status text DEFAULT 'active'::text NOT NULL,
    uploaded_at timestamp with time zone DEFAULT now() NOT NULL
);


ALTER TABLE public.document OWNER TO admin;

--
-- Name: document_document_id_seq; Type: SEQUENCE; Schema: public; Owner: admin
--

ALTER TABLE public.document ALTER COLUMN document_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.document_document_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: location; Type: TABLE; Schema: public; Owner: admin
--

CREATE TABLE public.location (
    location_id integer NOT NULL,
    company_id integer NOT NULL,
    location_name text NOT NULL,
    address text,
    latitude double precision,
    longitude double precision,
    description text,
    status text DEFAULT 'active'::text NOT NULL
);


ALTER TABLE public.location OWNER TO admin;

--
-- Name: location_location_id_seq; Type: SEQUENCE; Schema: public; Owner: admin
--

ALTER TABLE public.location ALTER COLUMN location_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.location_location_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: message; Type: TABLE; Schema: public; Owner: admin
--

CREATE TABLE public.message (
    message_id integer NOT NULL,
    conversation_id integer NOT NULL,
    model_id integer,
    sender_type text NOT NULL,
    message_content text NOT NULL,
    "timestamp" timestamp with time zone DEFAULT now() NOT NULL
);


ALTER TABLE public.message OWNER TO admin;

--
-- Name: message_message_id_seq; Type: SEQUENCE; Schema: public; Owner: admin
--

ALTER TABLE public.message ALTER COLUMN message_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.message_message_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: model; Type: TABLE; Schema: public; Owner: admin
--

CREATE TABLE public.model (
    model_id integer NOT NULL,
    model_name text NOT NULL,
    model_type text,
    version text,
    provider text,
    configuration jsonb,
    status text DEFAULT 'active'::text NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


ALTER TABLE public.model OWNER TO admin;

--
-- Name: model_model_id_seq; Type: SEQUENCE; Schema: public; Owner: admin
--

ALTER TABLE public.model ALTER COLUMN model_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.model_model_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: permission; Type: TABLE; Schema: public; Owner: admin
--

CREATE TABLE public.permission (
    permission_id integer NOT NULL,
    permission_name text NOT NULL,
    description text,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


ALTER TABLE public.permission OWNER TO admin;

--
-- Name: permission_permission_id_seq; Type: SEQUENCE; Schema: public; Owner: admin
--

ALTER TABLE public.permission ALTER COLUMN permission_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.permission_permission_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: role; Type: TABLE; Schema: public; Owner: admin
--

CREATE TABLE public.role (
    role_id integer NOT NULL,
    role_assigned text NOT NULL,
    description text
);


ALTER TABLE public.role OWNER TO admin;

--
-- Name: role_permission; Type: TABLE; Schema: public; Owner: admin
--

CREATE TABLE public.role_permission (
    role_id integer NOT NULL,
    permission_id integer NOT NULL
);


ALTER TABLE public.role_permission OWNER TO admin;

--
-- Name: role_role_id_seq; Type: SEQUENCE; Schema: public; Owner: admin
--

ALTER TABLE public.role ALTER COLUMN role_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.role_role_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: sensor; Type: TABLE; Schema: public; Owner: admin
--

CREATE TABLE public.sensor (
    sensor_id integer NOT NULL,
    device_id integer NOT NULL,
    sensor_type text NOT NULL,
    sensor_name text NOT NULL,
    unit text,
    status text DEFAULT 'active'::text NOT NULL,
    calibration_date timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


ALTER TABLE public.sensor OWNER TO admin;

--
-- Name: sensor_reading; Type: TABLE; Schema: public; Owner: admin
--

CREATE TABLE public.sensor_reading (
    reading_id bigint NOT NULL,
    sensor_id integer NOT NULL,
    recorded_at timestamp with time zone NOT NULL,
    value double precision NOT NULL,
    unit text,
    quality_status text,
    timeframe text,
    anomaly_tagging text
);


ALTER TABLE public.sensor_reading OWNER TO admin;

--
-- Name: sensor_reading_reading_id_seq; Type: SEQUENCE; Schema: public; Owner: admin
--

ALTER TABLE public.sensor_reading ALTER COLUMN reading_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.sensor_reading_reading_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: sensor_sensor_id_seq; Type: SEQUENCE; Schema: public; Owner: admin
--

ALTER TABLE public.sensor ALTER COLUMN sensor_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.sensor_sensor_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: user; Type: TABLE; Schema: public; Owner: admin
--

CREATE TABLE public."user" (
    user_id integer NOT NULL,
    company_id integer NOT NULL,
    role_id integer NOT NULL,
    name text NOT NULL,
    email text NOT NULL,
    password text,
    status text DEFAULT 'active'::text NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    last_login timestamp with time zone
);


ALTER TABLE public."user" OWNER TO admin;

--
-- Name: user_user_id_seq; Type: SEQUENCE; Schema: public; Owner: admin
--

ALTER TABLE public."user" ALTER COLUMN user_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.user_user_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: vbi; Type: TABLE; Schema: public; Owner: admin
--

CREATE TABLE public.vbi (
    vbi_id integer NOT NULL,
    model_id integer NOT NULL,
    name text NOT NULL,
    description text,
    version text,
    status text DEFAULT 'active'::text NOT NULL
);


ALTER TABLE public.vbi OWNER TO admin;

--
-- Name: vbi_vbi_id_seq; Type: SEQUENCE; Schema: public; Owner: admin
--

ALTER TABLE public.vbi ALTER COLUMN vbi_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.vbi_vbi_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: vds; Type: TABLE; Schema: public; Owner: admin
--

CREATE TABLE public.vds (
    vds_id integer NOT NULL,
    model_id integer NOT NULL,
    name text NOT NULL,
    description text,
    version text,
    status text DEFAULT 'active'::text NOT NULL
);


ALTER TABLE public.vds OWNER TO admin;

--
-- Name: vds_vds_id_seq; Type: SEQUENCE; Schema: public; Owner: admin
--

ALTER TABLE public.vds ALTER COLUMN vds_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.vds_vds_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Data for Name: chat_session; Type: TABLE DATA; Schema: public; Owner: admin
--

COPY public.chat_session (session_id, conversation_id, message_id, started_at, ended_at, status, total_tokens, created_at) FROM stdin;
\.


--
-- Data for Name: company; Type: TABLE DATA; Schema: public; Owner: admin
--

COPY public.company (company_id, company_name, company_email, company_phone, address, created_at, casdoor_org) FROM stdin;
1	Armstrong	admin@example.com	0000000000	Your Company Address	2026-10-30 13:07:42.134162+00	built-in
2	armstrong-environment-monitor	\N	\N	\N	2026-11-16 07:39:36.666684+00	armstrong-environment-monitor
\.


--
-- Data for Name: conversation; Type: TABLE DATA; Schema: public; Owner: admin
--

COPY public.conversation (conversation_id, user_id, model_id, conversation_title, conversation_type, started_at, last_activity) FROM stdin;
\.


--
-- Data for Name: dashboard; Type: TABLE DATA; Schema: public; Owner: admin
--

COPY public.dashboard (dashboard_id, user_id, dashboard_name, description, configuration, created_at, updated_at) FROM stdin;
\.


--
-- Data for Name: device; Type: TABLE DATA; Schema: public; Owner: admin
--

COPY public.device (device_id, location_id, device_name, serial_no, device_type, status, firmware_version, installation_date, last_seen, created_at) FROM stdin;
1	1	device	\N	\N	active	\N	\N	\N	2026-11-16 07:45:47.052316+00
\.


--
-- Data for Name: document; Type: TABLE DATA; Schema: public; Owner: admin
--

COPY public.document (document_id, company_id, uploaded_by, document_name, document_type, file_path, content, status, uploaded_at) FROM stdin;
\.


--
-- Data for Name: location; Type: TABLE DATA; Schema: public; Owner: admin
--

COPY public.location (location_id, company_id, location_name, address, latitude, longitude, description, status) FROM stdin;
1	2	hi	\N	\N	\N	\N	inactive
\.


--
-- Data for Name: message; Type: TABLE DATA; Schema: public; Owner: admin
--

COPY public.message (message_id, conversation_id, model_id, sender_type, message_content, "timestamp") FROM stdin;
\.


--
-- Data for Name: model; Type: TABLE DATA; Schema: public; Owner: admin
--

COPY public.model (model_id, model_name, model_type, version, provider, configuration, status, created_at) FROM stdin;
\.


--
-- Data for Name: permission; Type: TABLE DATA; Schema: public; Owner: admin
--

COPY public.permission (permission_id, permission_name, description, created_at) FROM stdin;
\.


--
-- Data for Name: role; Type: TABLE DATA; Schema: public; Owner: admin
--

COPY public.role (role_id, role_assigned, description) FROM stdin;
\.


--
-- Data for Name: role_permission; Type: TABLE DATA; Schema: public; Owner: admin
--

COPY public.role_permission (role_id, permission_id) FROM stdin;
\.


--
-- Data for Name: sensor; Type: TABLE DATA; Schema: public; Owner: admin
--

COPY public.sensor (sensor_id, device_id, sensor_type, sensor_name, unit, status, calibration_date, created_at) FROM stdin;
\.


--
-- Data for Name: sensor_reading; Type: TABLE DATA; Schema: public; Owner: admin
--

COPY public.sensor_reading (reading_id, sensor_id, recorded_at, value, unit, quality_status, timeframe, anomaly_tagging) FROM stdin;
\.


--
-- Data for Name: user; Type: TABLE DATA; Schema: public; Owner: admin
--

COPY public."user" (user_id, company_id, role_id, name, email, password, status, created_at, last_login) FROM stdin;
\.


--
-- Data for Name: vbi; Type: TABLE DATA; Schema: public; Owner: admin
--

COPY public.vbi (vbi_id, model_id, name, description, version, status) FROM stdin;
\.


--
-- Data for Name: vds; Type: TABLE DATA; Schema: public; Owner: admin
--

COPY public.vds (vds_id, model_id, name, description, version, status) FROM stdin;
\.


--
-- Name: chat_session_session_id_seq; Type: SEQUENCE SET; Schema: public; Owner: admin
--

SELECT pg_catalog.setval('public.chat_session_session_id_seq', 1, false);


--
-- Name: company_company_id_seq; Type: SEQUENCE SET; Schema: public; Owner: admin
--

SELECT pg_catalog.setval('public.company_company_id_seq', 2, true);


--
-- Name: conversation_conversation_id_seq; Type: SEQUENCE SET; Schema: public; Owner: admin
--

SELECT pg_catalog.setval('public.conversation_conversation_id_seq', 1, false);


--
-- Name: dashboard_dashboard_id_seq; Type: SEQUENCE SET; Schema: public; Owner: admin
--

SELECT pg_catalog.setval('public.dashboard_dashboard_id_seq', 1, false);


--
-- Name: device_device_id_seq; Type: SEQUENCE SET; Schema: public; Owner: admin
--

SELECT pg_catalog.setval('public.device_device_id_seq', 1, true);


--
-- Name: document_document_id_seq; Type: SEQUENCE SET; Schema: public; Owner: admin
--

SELECT pg_catalog.setval('public.document_document_id_seq', 1, false);


--
-- Name: location_location_id_seq; Type: SEQUENCE SET; Schema: public; Owner: admin
--

SELECT pg_catalog.setval('public.location_location_id_seq', 1, true);


--
-- Name: message_message_id_seq; Type: SEQUENCE SET; Schema: public; Owner: admin
--

SELECT pg_catalog.setval('public.message_message_id_seq', 1, false);


--
-- Name: model_model_id_seq; Type: SEQUENCE SET; Schema: public; Owner: admin
--

SELECT pg_catalog.setval('public.model_model_id_seq', 1, false);


--
-- Name: permission_permission_id_seq; Type: SEQUENCE SET; Schema: public; Owner: admin
--

SELECT pg_catalog.setval('public.permission_permission_id_seq', 1, false);


--
-- Name: role_role_id_seq; Type: SEQUENCE SET; Schema: public; Owner: admin
--

SELECT pg_catalog.setval('public.role_role_id_seq', 1, false);


--
-- Name: sensor_reading_reading_id_seq; Type: SEQUENCE SET; Schema: public; Owner: admin
--

SELECT pg_catalog.setval('public.sensor_reading_reading_id_seq', 1, false);


--
-- Name: sensor_sensor_id_seq; Type: SEQUENCE SET; Schema: public; Owner: admin
--

SELECT pg_catalog.setval('public.sensor_sensor_id_seq', 1, false);


--
-- Name: user_user_id_seq; Type: SEQUENCE SET; Schema: public; Owner: admin
--

SELECT pg_catalog.setval('public.user_user_id_seq', 1, false);


--
-- Name: vbi_vbi_id_seq; Type: SEQUENCE SET; Schema: public; Owner: admin
--

SELECT pg_catalog.setval('public.vbi_vbi_id_seq', 1, false);


--
-- Name: vds_vds_id_seq; Type: SEQUENCE SET; Schema: public; Owner: admin
--

SELECT pg_catalog.setval('public.vds_vds_id_seq', 1, false);


--
-- Name: chat_session chat_session_pkey; Type: CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.chat_session
    ADD CONSTRAINT chat_session_pkey PRIMARY KEY (session_id);


--
-- Name: company company_casdoor_org_key; Type: CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.company
    ADD CONSTRAINT company_casdoor_org_key UNIQUE (casdoor_org);


--
-- Name: company company_pkey; Type: CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.company
    ADD CONSTRAINT company_pkey PRIMARY KEY (company_id);


--
-- Name: conversation conversation_pkey; Type: CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.conversation
    ADD CONSTRAINT conversation_pkey PRIMARY KEY (conversation_id);


--
-- Name: dashboard dashboard_pkey; Type: CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.dashboard
    ADD CONSTRAINT dashboard_pkey PRIMARY KEY (dashboard_id);


--
-- Name: device device_pkey; Type: CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.device
    ADD CONSTRAINT device_pkey PRIMARY KEY (device_id);


--
-- Name: device device_serial_no_key; Type: CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.device
    ADD CONSTRAINT device_serial_no_key UNIQUE (serial_no);


--
-- Name: document document_pkey; Type: CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.document
    ADD CONSTRAINT document_pkey PRIMARY KEY (document_id);


--
-- Name: location location_pkey; Type: CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.location
    ADD CONSTRAINT location_pkey PRIMARY KEY (location_id);


--
-- Name: message message_pkey; Type: CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.message
    ADD CONSTRAINT message_pkey PRIMARY KEY (message_id);


--
-- Name: model model_pkey; Type: CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.model
    ADD CONSTRAINT model_pkey PRIMARY KEY (model_id);


--
-- Name: permission permission_permission_name_key; Type: CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.permission
    ADD CONSTRAINT permission_permission_name_key UNIQUE (permission_name);


--
-- Name: permission permission_pkey; Type: CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.permission
    ADD CONSTRAINT permission_pkey PRIMARY KEY (permission_id);


--
-- Name: role_permission role_permission_pkey; Type: CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.role_permission
    ADD CONSTRAINT role_permission_pkey PRIMARY KEY (role_id, permission_id);


--
-- Name: role role_pkey; Type: CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.role
    ADD CONSTRAINT role_pkey PRIMARY KEY (role_id);


--
-- Name: role role_role_assigned_key; Type: CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.role
    ADD CONSTRAINT role_role_assigned_key UNIQUE (role_assigned);


--
-- Name: sensor sensor_pkey; Type: CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.sensor
    ADD CONSTRAINT sensor_pkey PRIMARY KEY (sensor_id);


--
-- Name: sensor_reading sensor_reading_pkey; Type: CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.sensor_reading
    ADD CONSTRAINT sensor_reading_pkey PRIMARY KEY (reading_id);


--
-- Name: user user_email_key; Type: CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public."user"
    ADD CONSTRAINT user_email_key UNIQUE (email);


--
-- Name: user user_pkey; Type: CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public."user"
    ADD CONSTRAINT user_pkey PRIMARY KEY (user_id);


--
-- Name: vbi vbi_pkey; Type: CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.vbi
    ADD CONSTRAINT vbi_pkey PRIMARY KEY (vbi_id);


--
-- Name: vds vds_pkey; Type: CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.vds
    ADD CONSTRAINT vds_pkey PRIMARY KEY (vds_id);


--
-- Name: conversation_user_id_idx; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX conversation_user_id_idx ON public.conversation USING btree (user_id);


--
-- Name: device_location_id_idx; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX device_location_id_idx ON public.device USING btree (location_id);


--
-- Name: document_company_id_idx; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX document_company_id_idx ON public.document USING btree (company_id);


--
-- Name: location_company_id_idx; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX location_company_id_idx ON public.location USING btree (company_id);


--
-- Name: message_conversation_id_idx; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX message_conversation_id_idx ON public.message USING btree (conversation_id);


--
-- Name: sensor_device_id_idx; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX sensor_device_id_idx ON public.sensor USING btree (device_id);


--
-- Name: sensor_reading_sensor_id_recorded_at_idx; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX sensor_reading_sensor_id_recorded_at_idx ON public.sensor_reading USING btree (sensor_id, recorded_at DESC);


--
-- Name: user_company_id_idx; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX user_company_id_idx ON public."user" USING btree (company_id);


--
-- Name: chat_session chat_session_conversation_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.chat_session
    ADD CONSTRAINT chat_session_conversation_id_fkey FOREIGN KEY (conversation_id) REFERENCES public.conversation(conversation_id) ON DELETE CASCADE;


--
-- Name: chat_session chat_session_message_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.chat_session
    ADD CONSTRAINT chat_session_message_id_fkey FOREIGN KEY (message_id) REFERENCES public.message(message_id);


--
-- Name: conversation conversation_model_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.conversation
    ADD CONSTRAINT conversation_model_id_fkey FOREIGN KEY (model_id) REFERENCES public.model(model_id);


--
-- Name: conversation conversation_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.conversation
    ADD CONSTRAINT conversation_user_id_fkey FOREIGN KEY (user_id) REFERENCES public."user"(user_id);


--
-- Name: dashboard dashboard_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.dashboard
    ADD CONSTRAINT dashboard_user_id_fkey FOREIGN KEY (user_id) REFERENCES public."user"(user_id);


--
-- Name: device device_location_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.device
    ADD CONSTRAINT device_location_id_fkey FOREIGN KEY (location_id) REFERENCES public.location(location_id);


--
-- Name: document document_company_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.document
    ADD CONSTRAINT document_company_id_fkey FOREIGN KEY (company_id) REFERENCES public.company(company_id);


--
-- Name: document document_uploaded_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.document
    ADD CONSTRAINT document_uploaded_by_fkey FOREIGN KEY (uploaded_by) REFERENCES public."user"(user_id);


--
-- Name: location location_company_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.location
    ADD CONSTRAINT location_company_id_fkey FOREIGN KEY (company_id) REFERENCES public.company(company_id);


--
-- Name: message message_conversation_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.message
    ADD CONSTRAINT message_conversation_id_fkey FOREIGN KEY (conversation_id) REFERENCES public.conversation(conversation_id) ON DELETE CASCADE;


--
-- Name: message message_model_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.message
    ADD CONSTRAINT message_model_id_fkey FOREIGN KEY (model_id) REFERENCES public.model(model_id);


--
-- Name: role_permission role_permission_permission_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.role_permission
    ADD CONSTRAINT role_permission_permission_id_fkey FOREIGN KEY (permission_id) REFERENCES public.permission(permission_id) ON DELETE CASCADE;


--
-- Name: role_permission role_permission_role_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.role_permission
    ADD CONSTRAINT role_permission_role_id_fkey FOREIGN KEY (role_id) REFERENCES public.role(role_id) ON DELETE CASCADE;


--
-- Name: sensor sensor_device_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.sensor
    ADD CONSTRAINT sensor_device_id_fkey FOREIGN KEY (device_id) REFERENCES public.device(device_id);


--
-- Name: sensor_reading sensor_reading_sensor_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.sensor_reading
    ADD CONSTRAINT sensor_reading_sensor_id_fkey FOREIGN KEY (sensor_id) REFERENCES public.sensor(sensor_id);


--
-- Name: user user_company_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public."user"
    ADD CONSTRAINT user_company_id_fkey FOREIGN KEY (company_id) REFERENCES public.company(company_id);


--
-- Name: user user_role_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public."user"
    ADD CONSTRAINT user_role_id_fkey FOREIGN KEY (role_id) REFERENCES public.role(role_id);


--
-- Name: vbi vbi_model_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.vbi
    ADD CONSTRAINT vbi_model_id_fkey FOREIGN KEY (model_id) REFERENCES public.model(model_id);


--
-- Name: vds vds_model_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.vds
    ADD CONSTRAINT vds_model_id_fkey FOREIGN KEY (model_id) REFERENCES public.model(model_id);


--
-- PostgreSQL database dump complete
--

\unrestrict orZrsyQV5NoouUewL2nIVVeyeJaxr8YOyweTG54JF14c6Ctrab2VRCqzfJVJaJ7

