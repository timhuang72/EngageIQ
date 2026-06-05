"""
onboarding.py — 6-step onboarding wizard
"""

import streamlit as st
import sys, os, json
sys.path.append(os.path.join(os.path.dirname(__file__), ".."))
from utils.db import save_profile
from utils.config_loader import load_config
from pipeline.feedback import init_rl_weights

cfg = load_config()
DOMAINS = cfg.get("domains", [])

ALL_SKILLS = [
    "Python", "PyTorch", "TensorFlow", "NLP", "Transformers", "HuggingFace", "LLMs",
    "Machine Learning", "Deep Learning", "Kubernetes", "Docker", "CI/CD", "Terraform",
    "DevOps", "React", "Vue", "TypeScript", "CSS", "JavaScript", "SQL", "Pandas",
    "Spark", "Airflow", "Data Engineering", "Penetration Testing", "Network Security",
    "Cybersecurity", "AWS", "GCP", "Azure", "Serverless", "Flutter", "Swift", "Kotlin",
    "React Native", "Mobile Dev", "Solidity", "Web3", "Smart Contracts", "Blockchain",
    "C++", "Unity", "Game Dev", "C", "RTOS", "Embedded Systems", "Open Source",
    "Git", "HTML", "Product Management", "LangChain", "FAISS", "RAG", "Rust", "Go",
]

# Pre-built demo personas for quick demo switching
DEMO_PERSONAS = {
    "Sofia — ML Student": {
        "name": "Sofia", "goal": "portfolio", "engagement": "contribute",
        "skills": ["Python", "NLP", "PyTorch", "Machine Learning", "HuggingFace"],
        "experience": "intermediate", "time_per_week": "3-5",
        "platforms": ["github", "reddit"], "domains": ["Machine Learning", "AI Research", "Python Data Eng"],
        "top_domains": ["Machine Learning", "AI Research"],
    },
    "David — DevOps Engineer": {
        "name": "David", "goal": "community", "engagement": "discuss",
        "skills": ["Kubernetes", "Docker", "Terraform", "CI/CD", "AWS"],
        "experience": "advanced", "time_per_week": "3-5",
        "platforms": ["github", "reddit"], "domains": ["DevOps/K8s", "Cloud APIs", "Developer Tools"],
        "top_domains": ["DevOps/K8s", "Cloud APIs"],
    },
    "Lina — Data Journalist": {
        "name": "Lina", "goal": "trends", "engagement": "observe",
        "skills": ["Python", "SQL", "Data Engineering", "Pandas"],
        "experience": "intermediate", "time_per_week": "10+",
        "platforms": ["hn", "reddit"], "domains": ["Trending Open-Source", "AI Research", "Cybersecurity"],
        "top_domains": ["Trending Open-Source", "AI Research"],
    },
    "Raj — Startup Founder": {
        "name": "Raj", "goal": "portfolio", "engagement": "discuss",
        "skills": ["Product Management", "JavaScript", "AWS", "React"],
        "experience": "intermediate", "time_per_week": "3-5",
        "platforms": ["reddit", "hn"], "domains": ["B2B SaaS", "Developer Tools", "Trending Open-Source"],
        "top_domains": ["B2B SaaS", "Developer Tools"],
    },
}


def show_onboarding():
    st.title("⚡ EngageIQ")
    st.markdown("*Smart engagement opportunity scorer*")
    st.markdown("---")

    # Demo persona quick-load
    st.markdown("#### Quick start with a demo profile")
    cols = st.columns(4)
    for i, (persona_name, persona_data) in enumerate(DEMO_PERSONAS.items()):
        with cols[i]:
            if st.button(persona_name, use_container_width=True):
                _save_and_start(persona_data)
                return

    st.markdown("---")
    st.markdown("#### Or set up your own profile")

    # Step tracker
    if "wizard_step" not in st.session_state:
        st.session_state.wizard_step = 1
    if "wizard_data" not in st.session_state:
        st.session_state.wizard_data = {}

    step = st.session_state.wizard_step
    data = st.session_state.wizard_data

    # Progress bar
    progress = (step - 1) / 6
    st.progress(progress, text=f"Step {step} of 6")
    st.markdown("")

    if step == 1:
        _step1(data)
    elif step == 2:
        _step2(data)
    elif step == 3:
        _step3(data)
    elif step == 4:
        _step4(data)
    elif step == 5:
        _step5(data)
    elif step == 6:
        _step6(data)
    elif step == 7:
        _step_confirm(data)


def _step1(data):
    st.markdown("### What do you want to get out of this?")
    st.caption("This shapes the type of opportunities we surface for you")

    options = {
        "portfolio": ("Build my portfolio", "I want visible contributions that show up on my GitHub and profile"),
        "learn":     ("Learn and grow", "I want to find content that teaches me new things"),
        "community": ("Find my community", "I want to connect with people who share my interests"),
        "trends":    ("Spot trends early", "I want to know what's emerging before everyone else does"),
    }
    col1, col2 = st.columns(2)
    selected = data.get("goal")

    for i, (val, (label, desc)) in enumerate(options.items()):
        col = col1 if i % 2 == 0 else col2
        with col:
            border = "2px solid #7F77DD" if selected == val else "1px solid #ddd"
            st.markdown(f"""
            <div style="border:{border};border-radius:8px;padding:12px;margin-bottom:8px;cursor:pointer;
                        background:{'#EEEDFE' if selected == val else 'white'}">
                <b style="color:{'#3C3489' if selected == val else '#111'}">{label}</b><br>
                <span style="font-size:12px;color:{'#534AB7' if selected == val else '#666'}">{desc}</span>
            </div>""", unsafe_allow_html=True)
            if st.button(f"Select: {label}", key=f"goal_{val}", use_container_width=True):
                data["goal"] = val
                st.session_state.wizard_data = data
                st.rerun()

    if selected:
        st.success(f"✓ Selected: {options[selected][0]}")
        if st.button("Next →", type="primary"):
            st.session_state.wizard_step = 2
            st.rerun()


def _step2(data):
    st.markdown("### How do you plan to engage?")
    st.caption("This adjusts how we weight visibility, effort, and community signals")

    options = {
        "contribute": ("Actively contribute", "I'll open PRs, comment on issues, reply to posts"),
        "read":       ("Mostly just read", "I'll follow along but rarely post or contribute"),
        "discuss":    ("Join conversations", "I'll jump into discussions and share my opinions"),
        "observe":    ("Observe and analyze", "I'll track patterns and data without participating"),
    }
    col1, col2 = st.columns(2)
    selected = data.get("engagement")

    for i, (val, (label, desc)) in enumerate(options.items()):
        col = col1 if i % 2 == 0 else col2
        with col:
            border = "2px solid #7F77DD" if selected == val else "1px solid #ddd"
            st.markdown(f"""
            <div style="border:{border};border-radius:8px;padding:12px;margin-bottom:8px;
                        background:{'#EEEDFE' if selected == val else 'white'}">
                <b style="color:{'#3C3489' if selected == val else '#111'}">{label}</b><br>
                <span style="font-size:12px;color:{'#534AB7' if selected == val else '#666'}">{desc}</span>
            </div>""", unsafe_allow_html=True)
            if st.button(f"Select: {label}", key=f"eng_{val}", use_container_width=True):
                data["engagement"] = val
                st.session_state.wizard_data = data
                st.rerun()

    col_back, col_next = st.columns([1, 3])
    with col_back:
        if st.button("← Back"):
            st.session_state.wizard_step = 1
            st.rerun()
    with col_next:
        if selected and st.button("Next →", type="primary"):
            st.session_state.wizard_step = 3
            st.rerun()


def _step3(data):
    st.markdown("### What are your skills?")
    st.caption("Pick from the list or type your own — these feed directly into your personalized ranking")

    if "skills" not in data:
        data["skills"] = []

    search = st.text_input("Search skills (or type a custom skill and press Enter)", key="skill_search")

    filtered = [s for s in ALL_SKILLS if search.lower() in s.lower()] if search else ALL_SKILLS

    # Add custom skill on Enter
    if search and search not in ALL_SKILLS and search not in data["skills"]:
        if st.button(f"+ Add custom: '{search}'"):
            data["skills"].append(search)
            st.session_state.wizard_data = data
            st.rerun()

    # Skill grid
    cols = st.columns(5)
    for i, skill in enumerate(filtered[:30]):
        with cols[i % 5]:
            is_added = skill in data["skills"]
            if st.button(
                f"{'✓ ' if is_added else ''}{skill}",
                key=f"skill_{skill}",
                use_container_width=True,
                type="primary" if is_added else "secondary"
            ):
                if is_added:
                    data["skills"].remove(skill)
                else:
                    data["skills"].append(skill)
                st.session_state.wizard_data = data
                st.rerun()

    if data["skills"]:
        st.markdown(f"**Selected ({len(data['skills'])}):** " + " · ".join(data["skills"]))

    col_back, col_next = st.columns([1, 3])
    with col_back:
        if st.button("← Back"):
            st.session_state.wizard_step = 2
            st.rerun()
    with col_next:
        if data["skills"] and st.button("Next →", type="primary"):
            st.session_state.wizard_step = 4
            st.rerun()


def _step4(data):
    st.markdown("### Your experience and availability")
    st.caption("This helps us match effort level so opportunities feel achievable")

    col1, col2 = st.columns(2)

    with col1:
        st.markdown("**Experience level**")
        exp_options = {
            "beginner":     ("Beginner", "Still learning the fundamentals"),
            "intermediate": ("Intermediate", "Comfortable but still growing"),
            "advanced":     ("Advanced", "Handle complex, senior-level work"),
            "expert":       ("Expert", "Domain specialist"),
        }
        for val, (label, desc) in exp_options.items():
            selected = data.get("experience") == val
            border = "2px solid #7F77DD" if selected else "1px solid #ddd"
            st.markdown(f"""<div style="border:{border};border-radius:8px;padding:8px 12px;margin-bottom:6px;
                background:{'#EEEDFE' if selected else 'white'}">
                <b style="color:{'#3C3489' if selected else '#111'};font-size:13px">{label}</b><br>
                <span style="font-size:11px;color:#666">{desc}</span></div>""", unsafe_allow_html=True)
            if st.button(label, key=f"exp_{val}", use_container_width=True):
                data["experience"] = val
                st.session_state.wizard_data = data
                st.rerun()

    with col2:
        st.markdown("**Time available per week**")
        time_options = {
            "1-2":  ("1–2 hrs", "Just browsing, low commitment"),
            "3-5":  ("3–5 hrs", "Casual but consistent"),
            "5-10": ("5–10 hrs", "Serious about engaging"),
            "10+":  ("10+ hrs", "Fully committed"),
        }
        for val, (label, desc) in time_options.items():
            selected = data.get("time_per_week") == val
            border = "2px solid #7F77DD" if selected else "1px solid #ddd"
            st.markdown(f"""<div style="border:{border};border-radius:8px;padding:8px 12px;margin-bottom:6px;
                background:{'#EEEDFE' if selected else 'white'}">
                <b style="color:{'#3C3489' if selected else '#111'};font-size:13px">{label}</b><br>
                <span style="font-size:11px;color:#666">{desc}</span></div>""", unsafe_allow_html=True)
            if st.button(label, key=f"time_{val}", use_container_width=True):
                data["time_per_week"] = val
                st.session_state.wizard_data = data
                st.rerun()

    col_back, col_next = st.columns([1, 3])
    with col_back:
        if st.button("← Back"):
            st.session_state.wizard_step = 3
            st.rerun()
    with col_next:
        if data.get("experience") and data.get("time_per_week"):
            if st.button("Next →", type="primary"):
                st.session_state.wizard_step = 5
                st.rerun()


def _step5(data):
    st.markdown("### Which platforms do you prefer?")
    st.caption("Select both or just one — then rank them by preference")

    if "platforms" not in data:
        data["platforms"] = []

    platform_info = {
        "github": ("GitHub", "Issues, repos, PRs, discussions"),
        "hn":     ("Hacker News", "Tech stories, Ask HN, Show HN"),
    }

    cols = st.columns(3)
    for i, (val, (label, desc)) in enumerate(platform_info.items()):
        with cols[i]:
            is_sel = val in data["platforms"]
            border = "2px solid #7F77DD" if is_sel else "1px solid #ddd"
            st.markdown(f"""<div style="border:{border};border-radius:8px;padding:12px;text-align:center;
                background:{'#EEEDFE' if is_sel else 'white'}">
                <b style="color:{'#3C3489' if is_sel else '#111'}">{label}</b><br>
                <span style="font-size:11px;color:#666">{desc}</span></div>""", unsafe_allow_html=True)
            if st.button(f"{'✓ ' if is_sel else ''}{label}", key=f"plat_{val}", use_container_width=True):
                if is_sel:
                    data["platforms"].remove(val)
                else:
                    data["platforms"].append(val)
                st.session_state.wizard_data = data
                st.rerun()

    if len(data["platforms"]) > 1:
        st.markdown("**Rank your platforms (drag to reorder):**")
        for i, p in enumerate(data["platforms"]):
            c1, c2, c3 = st.columns([3, 1, 1])
            weight = "60%" if i == 0 else "40%" if i == 1 else "20%"
            with c1:
                st.markdown(f"**{i+1}.** {platform_info[p][0]} — {weight} weight")
            with c2:
                if i > 0 and st.button("↑", key=f"up_{p}"):
                    data["platforms"][i], data["platforms"][i-1] = data["platforms"][i-1], data["platforms"][i]
                    st.session_state.wizard_data = data
                    st.rerun()
            with c3:
                if i < len(data["platforms"]) - 1 and st.button("↓", key=f"dn_{p}"):
                    data["platforms"][i], data["platforms"][i+1] = data["platforms"][i+1], data["platforms"][i]
                    st.session_state.wizard_data = data
                    st.rerun()

    col_back, col_next = st.columns([1, 3])
    with col_back:
        if st.button("← Back"):
            st.session_state.wizard_step = 4
            st.rerun()
    with col_next:
        if data["platforms"] and st.button("Next →", type="primary"):
            st.session_state.wizard_step = 6
            st.rerun()


def _step6(data):
    st.markdown("### Pick your top areas")
    st.caption("Select up to 6 domains you care about, then highlight your top 3")

    if "domains" not in data:
        data["domains"] = []
    if "top_domains" not in data:
        data["top_domains"] = []

    selected = data["domains"]
    top3 = data["top_domains"]
    can_select_more = len(selected) < 6

    st.markdown(f"**{len(selected)}/6 selected** — click once to select, again to mark as top 3 (green)")

    cols = st.columns(3)
    for i, domain in enumerate(DOMAINS):
        with cols[i % 3]:
            in_top3 = domain in top3
            in_selected = domain in selected
            is_disabled = not in_selected and not can_select_more

            if in_top3:
                border = "2px solid #1D9E75"
                bg = "#E1F5EE"
                label = f"★ {domain}"
            elif in_selected:
                border = "2px solid #7F77DD"
                bg = "#EEEDFE"
                label = f"✓ {domain}"
            else:
                border = "1px solid #ddd"
                bg = "#f9f9f9" if is_disabled else "white"
                label = domain

            st.markdown(f"""<div style="border:{border};border-radius:6px;padding:6px 10px;margin-bottom:4px;
                background:{bg};opacity:{'0.4' if is_disabled else '1'}">
                <span style="font-size:12px">{label}</span></div>""", unsafe_allow_html=True)

            if not is_disabled:
                if st.button(domain, key=f"dom_{domain}", use_container_width=True):
                    if domain in top3:
                        top3.remove(domain)
                        selected.remove(domain)
                    elif domain in selected:
                        if len(top3) < 3:
                            top3.append(domain)
                        else:
                            selected.remove(domain)
                    else:
                        selected.append(domain)
                    data["domains"] = selected
                    data["top_domains"] = top3
                    st.session_state.wizard_data = data
                    st.rerun()

    if top3:
        st.success(f"★ Top 3: {', '.join(top3)} — these get a score boost from day one")
    elif selected:
        st.info("Click a selected domain again to mark it as a top 3 favorite")

    col_back, col_next, col_skip = st.columns([1, 2, 1])
    with col_back:
        if st.button("← Back"):
            st.session_state.wizard_step = 5
            st.rerun()
    with col_skip:
        if st.button("Skip — equal weights"):
            data["top_domains"] = []
            st.session_state.wizard_data = data
            st.session_state.wizard_step = 7
            st.rerun()
    with col_next:
        if selected and st.button("Review & finish →", type="primary"):
            st.session_state.wizard_step = 7
            st.rerun()


def _step_confirm(data):
    st.markdown("### You're all set!")
    st.caption("Review your profile before we find your opportunities")

    name = st.text_input("Your name", value=data.get("name", ""), placeholder="Enter your name")
    data["name"] = name

    skills = data.get("skills", [])
    top_domains = data.get("top_domains", [])
    domains = data.get("domains", [])
    platforms = data.get("platforms", [])

    col1, col2 = st.columns(2)
    with col1:
        st.markdown(f"**Goal:** {data.get('goal', '').replace('_', ' ').title()}")
        st.markdown(f"**Engagement:** {data.get('engagement', '').title()}")
        st.markdown(f"**Experience:** {data.get('experience', '').title()}")
        st.markdown(f"**Time/week:** {data.get('time_per_week', '')} hrs")
    with col2:
        st.markdown(f"**Skills:** {', '.join(skills[:6])}" + ("..." if len(skills) > 6 else ""))
        st.markdown(f"**Platforms:** {', '.join(platforms)}")
        st.markdown(f"**Top domains:** {', '.join(top_domains) if top_domains else 'All equal'}")
        st.markdown(f"**All domains:** {', '.join(domains)}")

    col_back, col_start = st.columns([1, 3])
    with col_back:
        if st.button("← Back"):
            st.session_state.wizard_step = 6
            st.rerun()
    with col_start:
        if name and st.button("⚡ Find my opportunities", type="primary", use_container_width=True):
            _save_and_start(data)


def _save_and_start(profile_data: dict):
    """Save profile to DB, init RL weights, start the app"""
    profile_id = save_profile(profile_data)
    init_rl_weights(profile_id, profile_data["goal"], profile_data["engagement"])
    st.session_state.profile = profile_data
    st.session_state.profile_id = profile_id
    st.session_state.page = "Feed"
    st.rerun()
