---
tags: [skill-creator]
max_turns: 40
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

We have an older SwiftUI app in this folder that wasn't made with start-ios (app in Legacy/, a local package in Modules/). I want the same quality gates the new Tezca projects get so the agents stop breaking the structure. Set it up, but don't change any of my app code. The folder is already a git repo.

Input files: .github/workflows/release.yml, Legacy.xcodeproj/project.pbxproj, Legacy/LegacyApp.swift, Modules/Package.swift, Modules/Sources/Home/HomeView.swift
