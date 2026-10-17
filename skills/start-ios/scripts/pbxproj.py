"""Minimal generator and patcher for Xcode project files (objectVersion 77, Xcode 16+).

Two entry points:

* ``render_project(...)`` writes a brand-new thin app project whose sources live in a
  file-system-synchronized folder, so adding Swift files never requires editing the pbxproj.
* ``link_local_package(...)`` adds a local Swift package (``Packages``) and one of its
  products to an existing app target. It is idempotent.
"""
from __future__ import annotations

import hashlib
import re
from pathlib import Path


def oid(*parts: str) -> str:
    """Deterministic 24-hex-char object id, stable across runs."""
    return hashlib.sha1("/".join(parts).encode()).hexdigest()[:24].upper()


def render_project(app_name: str, min_ios: str, team_id: str = "") -> str:
    a = app_name
    ids = {k: oid(a, k) for k in [
        "project", "mainGroup", "productsGroup", "appGroup", "configGroup", "packagesRef",
        "target", "product", "sources", "frameworks", "resources",
        "projConfigList", "targetConfigList",
        "projDebug", "projRelease", "tgtDebug", "tgtRelease",
        "xcDev", "xcProd", "infoPlist",
        "pkgRef", "pkgProduct", "pkgBuildFile",
    ]}

    def proj_cfg(key: str, name: str, debug: bool) -> str:
        common = f"""				ALWAYS_SEARCH_USER_PATHS = NO;
				ASSETCATALOG_COMPILER_GENERATE_SWIFT_ASSET_SYMBOL_EXTENSIONS = YES;
				CLANG_ENABLE_MODULES = YES;
				CLANG_ENABLE_OBJC_ARC = YES;
				COPY_PHASE_STRIP = NO;
				ENABLE_STRICT_OBJC_MSGSEND = YES;
				ENABLE_USER_SCRIPT_SANDBOXING = YES;
				GCC_C_LANGUAGE_STANDARD = gnu17;
				IPHONEOS_DEPLOYMENT_TARGET = {min_ios};
				LOCALIZATION_PREFERS_STRING_CATALOGS = YES;
				MTL_FAST_MATH = YES;
				SDKROOT = iphoneos;
				STRING_CATALOG_GENERATE_SYMBOLS = YES;
				SWIFT_VERSION = 6.0;
"""
        if debug:
            extra = """				DEBUG_INFORMATION_FORMAT = dwarf;
				ENABLE_TESTABILITY = YES;
				GCC_DYNAMIC_NO_PIC = NO;
				GCC_OPTIMIZATION_LEVEL = 0;
				GCC_PREPROCESSOR_DEFINITIONS = (
					"DEBUG=1",
					"$(inherited)",
				);
				MTL_ENABLE_DEBUG_INFO = INCLUDE_SOURCE;
				ONLY_ACTIVE_ARCH = YES;
				SWIFT_ACTIVE_COMPILATION_CONDITIONS = "DEBUG $(inherited)";
				SWIFT_OPTIMIZATION_LEVEL = "-Onone";
"""
        else:
            extra = """				DEBUG_INFORMATION_FORMAT = "dwarf-with-dsym";
				ENABLE_NS_ASSERTIONS = NO;
				MTL_ENABLE_DEBUG_INFO = NO;
				SWIFT_COMPILATION_MODE = wholemodule;
				VALIDATE_PRODUCT = YES;
"""
        return f"""		{ids[key]} /* {name} */ = {{
			isa = XCBuildConfiguration;
			buildSettings = {{
{common}{extra}			}};
			name = {name};
		}};
"""

    def tgt_cfg(key: str, name: str, xc: str, xc_name: str) -> str:
        team = f"				DEVELOPMENT_TEAM = {team_id};\n" if team_id else ""
        return f"""		{ids[key]} /* {name} */ = {{
			isa = XCBuildConfiguration;
			baseConfigurationReference = {ids[xc]} /* {xc_name} */;
			buildSettings = {{
				ASSETCATALOG_COMPILER_APPICON_NAME = AppIcon;
				ASSETCATALOG_COMPILER_GLOBAL_ACCENT_COLOR_NAME = AccentColor;
				CODE_SIGN_STYLE = Automatic;
				CURRENT_PROJECT_VERSION = 1;
{team}				ENABLE_PREVIEWS = YES;
				GENERATE_INFOPLIST_FILE = YES;
				INFOPLIST_FILE = Config/Info.plist;
				INFOPLIST_KEY_CFBundleDisplayName = "$(APP_DISPLAY_NAME)";
				INFOPLIST_KEY_UIApplicationSceneManifest_Generation = YES;
				INFOPLIST_KEY_UIApplicationSupportsIndirectInputEvents = YES;
				INFOPLIST_KEY_UILaunchScreen_Generation = YES;
				INFOPLIST_KEY_UISupportedInterfaceOrientations_iPad = "UIInterfaceOrientationPortrait UIInterfaceOrientationPortraitUpsideDown UIInterfaceOrientationLandscapeLeft UIInterfaceOrientationLandscapeRight";
				INFOPLIST_KEY_UISupportedInterfaceOrientations_iPhone = "UIInterfaceOrientationPortrait UIInterfaceOrientationLandscapeLeft UIInterfaceOrientationLandscapeRight";
				LD_RUNPATH_SEARCH_PATHS = (
					"$(inherited)",
					"@executable_path/Frameworks",
				);
				MARKETING_VERSION = 1.0;
				PRODUCT_NAME = "$(TARGET_NAME)";
				SWIFT_EMIT_LOC_STRINGS = YES;
				SWIFT_VERSION = 6.0;
				TARGETED_DEVICE_FAMILY = "1,2";
			}};
			name = {name};
		}};
"""

    return f"""// !$*UTF8*$!
{{
	archiveVersion = 1;
	classes = {{
	}};
	objectVersion = 77;
	objects = {{

/* Begin PBXBuildFile section */
		{ids['pkgBuildFile']} /* AppFeature in Frameworks */ = {{isa = PBXBuildFile; productRef = {ids['pkgProduct']} /* AppFeature */; }};
/* End PBXBuildFile section */

/* Begin PBXFileReference section */
		{ids['product']} /* {a}.app */ = {{isa = PBXFileReference; explicitFileType = wrapper.application; includeInIndex = 0; path = {a}.app; sourceTree = BUILT_PRODUCTS_DIR; }};
		{ids['xcDev']} /* Dev.xcconfig */ = {{isa = PBXFileReference; lastKnownFileType = text.xcconfig; path = Dev.xcconfig; sourceTree = "<group>"; }};
		{ids['xcProd']} /* Prod.xcconfig */ = {{isa = PBXFileReference; lastKnownFileType = text.xcconfig; path = Prod.xcconfig; sourceTree = "<group>"; }};
		{ids['infoPlist']} /* Info.plist */ = {{isa = PBXFileReference; lastKnownFileType = text.plist.xml; path = Info.plist; sourceTree = "<group>"; }};
		{ids['packagesRef']} /* Packages */ = {{isa = PBXFileReference; lastKnownFileType = wrapper; path = Packages; sourceTree = "<group>"; }};
/* End PBXFileReference section */

/* Begin PBXFileSystemSynchronizedRootGroup section */
		{ids['appGroup']} /* {a} */ = {{
			isa = PBXFileSystemSynchronizedRootGroup;
			path = {a};
			sourceTree = "<group>";
		}};
/* End PBXFileSystemSynchronizedRootGroup section */

/* Begin PBXFrameworksBuildPhase section */
		{ids['frameworks']} /* Frameworks */ = {{
			isa = PBXFrameworksBuildPhase;
			buildActionMask = 2147483647;
			files = (
				{ids['pkgBuildFile']} /* AppFeature in Frameworks */,
			);
			runOnlyForDeploymentPostprocessing = 0;
		}};
/* End PBXFrameworksBuildPhase section */

/* Begin PBXGroup section */
		{ids['mainGroup']} = {{
			isa = PBXGroup;
			children = (
				{ids['appGroup']} /* {a} */,
				{ids['packagesRef']} /* Packages */,
				{ids['configGroup']} /* Config */,
				{ids['productsGroup']} /* Products */,
			);
			sourceTree = "<group>";
		}};
		{ids['configGroup']} /* Config */ = {{
			isa = PBXGroup;
			children = (
				{ids['xcDev']} /* Dev.xcconfig */,
				{ids['xcProd']} /* Prod.xcconfig */,
				{ids['infoPlist']} /* Info.plist */,
			);
			path = Config;
			sourceTree = "<group>";
		}};
		{ids['productsGroup']} /* Products */ = {{
			isa = PBXGroup;
			children = (
				{ids['product']} /* {a}.app */,
			);
			name = Products;
			sourceTree = "<group>";
		}};
/* End PBXGroup section */

/* Begin PBXNativeTarget section */
		{ids['target']} /* {a} */ = {{
			isa = PBXNativeTarget;
			buildConfigurationList = {ids['targetConfigList']} /* Build configuration list for PBXNativeTarget "{a}" */;
			buildPhases = (
				{ids['sources']} /* Sources */,
				{ids['frameworks']} /* Frameworks */,
				{ids['resources']} /* Resources */,
			);
			buildRules = (
			);
			dependencies = (
			);
			fileSystemSynchronizedGroups = (
				{ids['appGroup']} /* {a} */,
			);
			name = {a};
			packageProductDependencies = (
				{ids['pkgProduct']} /* AppFeature */,
			);
			productName = {a};
			productReference = {ids['product']} /* {a}.app */;
			productType = "com.apple.product-type.application";
		}};
/* End PBXNativeTarget section */

/* Begin PBXProject section */
		{ids['project']} /* Project object */ = {{
			isa = PBXProject;
			attributes = {{
				BuildIndependentTargetsInParallel = 1;
				LastSwiftUpdateCheck = 1600;
				LastUpgradeCheck = 1600;
				TargetAttributes = {{
					{ids['target']} = {{
						CreatedOnToolsVersion = 16.0;
					}};
				}};
			}};
			buildConfigurationList = {ids['projConfigList']} /* Build configuration list for PBXProject "{a}" */;
			developmentRegion = en;
			hasScannedForEncodings = 0;
			knownRegions = (
				en,
				es,
				Base,
			);
			mainGroup = {ids['mainGroup']};
			minimizedProjectReferenceProxies = 1;
			packageReferences = (
				{ids['pkgRef']} /* XCLocalSwiftPackageReference "Packages" */,
			);
			preferredProjectObjectVersion = 77;
			productRefGroup = {ids['productsGroup']} /* Products */;
			projectDirPath = "";
			projectRoot = "";
			targets = (
				{ids['target']} /* {a} */,
			);
		}};
/* End PBXProject section */

/* Begin PBXResourcesBuildPhase section */
		{ids['resources']} /* Resources */ = {{
			isa = PBXResourcesBuildPhase;
			buildActionMask = 2147483647;
			files = (
			);
			runOnlyForDeploymentPostprocessing = 0;
		}};
/* End PBXResourcesBuildPhase section */

/* Begin PBXSourcesBuildPhase section */
		{ids['sources']} /* Sources */ = {{
			isa = PBXSourcesBuildPhase;
			buildActionMask = 2147483647;
			files = (
			);
			runOnlyForDeploymentPostprocessing = 0;
		}};
/* End PBXSourcesBuildPhase section */

/* Begin XCBuildConfiguration section */
{proj_cfg('projDebug', 'Debug', True)}{proj_cfg('projRelease', 'Release', False)}{tgt_cfg('tgtDebug', 'Debug', 'xcDev', 'Dev.xcconfig')}{tgt_cfg('tgtRelease', 'Release', 'xcProd', 'Prod.xcconfig')}/* End XCBuildConfiguration section */

/* Begin XCConfigurationList section */
		{ids['projConfigList']} /* Build configuration list for PBXProject "{a}" */ = {{
			isa = XCConfigurationList;
			buildConfigurations = (
				{ids['projDebug']} /* Debug */,
				{ids['projRelease']} /* Release */,
			);
			defaultConfigurationIsVisible = 0;
			defaultConfigurationName = Release;
		}};
		{ids['targetConfigList']} /* Build configuration list for PBXNativeTarget "{a}" */ = {{
			isa = XCConfigurationList;
			buildConfigurations = (
				{ids['tgtDebug']} /* Debug */,
				{ids['tgtRelease']} /* Release */,
			);
			defaultConfigurationIsVisible = 0;
			defaultConfigurationName = Release;
		}};
/* End XCConfigurationList section */

/* Begin XCLocalSwiftPackageReference section */
		{ids['pkgRef']} /* XCLocalSwiftPackageReference "Packages" */ = {{
			isa = XCLocalSwiftPackageReference;
			relativePath = Packages;
		}};
/* End XCLocalSwiftPackageReference section */

/* Begin XCSwiftPackageProductDependency section */
		{ids['pkgProduct']} /* AppFeature */ = {{
			isa = XCSwiftPackageProductDependency;
			productName = AppFeature;
		}};
/* End XCSwiftPackageProductDependency section */
	}};
	rootObject = {ids['project']} /* Project object */;
}}
"""


def render_scheme(app_name: str, target_id: str, run_config: str, archive_config: str = "Release",
                  environment: dict[str, str] | None = None) -> str:
    """Shared scheme so `xcodebuild -scheme` works without opening Xcode first.

    `environment` becomes launch-time environment variables (used by the Local scheme to point
    a Debug build at a local server without a third build configuration)."""
    env = ""
    if environment:
        entries = "".join(
            f'         <EnvironmentVariable key = "{k}" value = "{v}" isEnabled = "YES">\n         </EnvironmentVariable>\n'
            for k, v in environment.items())
        env = f"      <EnvironmentVariables>\n{entries}      </EnvironmentVariables>\n"
    ref = f"""            <BuildableReference
               BuildableIdentifier = "primary"
               BlueprintIdentifier = "{target_id}"
               BuildableName = "{app_name}.app"
               BlueprintName = "{app_name}"
               ReferencedContainer = "container:{app_name}.xcodeproj">
            </BuildableReference>"""
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<Scheme LastUpgradeVersion = "1600" version = "1.7">
   <BuildAction parallelizeBuildables = "YES" buildImplicitDependencies = "YES">
      <BuildActionEntries>
         <BuildActionEntry buildForTesting = "YES" buildForRunning = "YES" buildForProfiling = "YES" buildForArchiving = "YES" buildForAnalyzing = "YES">
{ref}
         </BuildActionEntry>
      </BuildActionEntries>
   </BuildAction>
   <TestAction buildConfiguration = "{run_config}" selectedDebuggerIdentifier = "Xcode.DebuggerFoundation.Debugger.LLDB" selectedLauncherIdentifier = "Xcode.DebuggerFoundation.Launcher.LLDB" shouldUseLaunchSchemeArgsEnv = "YES" shouldAutocreateTestPlan = "YES">
   </TestAction>
   <LaunchAction buildConfiguration = "{run_config}" selectedDebuggerIdentifier = "Xcode.DebuggerFoundation.Debugger.LLDB" selectedLauncherIdentifier = "Xcode.DebuggerFoundation.Launcher.LLDB" launchStyle = "0" useCustomWorkingDirectory = "NO" ignoresPersistentStateOnLaunch = "NO" debugDocumentVersioning = "YES" debugServiceExtension = "internal" allowLocationSimulation = "YES">
      <BuildableProductRunnable runnableDebuggingMode = "0">
{ref}
      </BuildableProductRunnable>
{env}   </LaunchAction>
   <ProfileAction buildConfiguration = "Release" shouldUseLaunchSchemeArgsEnv = "YES" savedToolIdentifier = "" useCustomWorkingDirectory = "NO" debugDocumentVersioning = "YES">
      <BuildableProductRunnable runnableDebuggingMode = "0">
{ref}
      </BuildableProductRunnable>
   </ProfileAction>
   <AnalyzeAction buildConfiguration = "{run_config}">
   </AnalyzeAction>
   <ArchiveAction buildConfiguration = "{archive_config}" revealArchiveInOrganizer = "YES">
   </ArchiveAction>
</Scheme>
"""


# ---------------------------------------------------------------------------
# Patching an existing project
# ---------------------------------------------------------------------------

def _insert_section(text: str, section: str, entry: str) -> str:
    begin = f"/* Begin {section} section */\n"
    end = f"/* End {section} section */\n"
    if begin in text:
        return text.replace(end, entry + end, 1)
    block = begin + entry + end
    return text.replace("/* End PBXBuildFile section */\n", "/* End PBXBuildFile section */\n\n" + block, 1) \
        if "/* End PBXBuildFile section */" in text else text.replace("\tobjects = {\n", "\tobjects = {\n\n" + block, 1)


def _append_to_list(text: str, object_id: str, key: str, item: str) -> str:
    """Appends `item` to the `key = ( ... );` list inside object `object_id`, creating the list if needed."""
    obj_start = re.search(rf"\t\t{object_id}(?: /\*[^*]*\*/)? = \{{", text)
    if not obj_start:
        raise ValueError(f"object {object_id} not found")
    obj_end = text.index("\n\t\t};\n", obj_start.end())
    body = text[obj_start.end():obj_end]
    list_match = re.search(rf"\n(\t+){key} = \(\n(.*?)\n\t+\);", body, re.S)
    if list_match:
        if item.split(" ")[0] in list_match.group(2):
            return text
        indent = list_match.group(1)
        insert_at = obj_start.end() + list_match.end(2)
        return text[:insert_at] + f"\n{indent}\t{item}," + text[insert_at:]
    insert_at = obj_end
    return text[:insert_at] + f"\n\t\t\t{key} = (\n\t\t\t\t{item},\n\t\t\t);" + text[insert_at:]


def link_local_package(pbxproj: Path, target_name: str, package_path: str = "Packages", product: str = "AppFeature") -> bool:
    """Adds `package_path` as a local package and links `product` into `target_name`.

    Returns False when it was already linked.
    """
    text = pbxproj.read_text()
    if f"productName = {product};" in text and f"relativePath = {package_path};" in text:
        return False

    project_id = re.search(r"rootObject = (\w+)", text).group(1)
    target = re.search(rf"\t\t(\w+) /\* {re.escape(target_name)} \*/ = \{{\n\t\t\tisa = PBXNativeTarget;", text)
    if not target:
        raise ValueError(f"PBXNativeTarget '{target_name}' not found in {pbxproj}")
    target_id = target.group(1)
    target_end = text.index("\n\t\t};\n", target.end())
    phases = re.search(r"buildPhases = \((.*?)\);", text[target.end():target_end], re.S).group(1)
    frameworks_id = None
    for phase_id in re.findall(r"(\w{24})", phases):
        if re.search(rf"\t\t{phase_id} /\* [^*]+ \*/ = \{{\n\t\t\tisa = PBXFrameworksBuildPhase;", text):
            frameworks_id = phase_id

    pkg_ref = oid(target_name, "localPackage", package_path)
    prod_dep = oid(target_name, "productDependency", product)
    build_file = oid(target_name, "buildFile", product)

    text = _insert_section(text, "XCLocalSwiftPackageReference",
                           f"\t\t{pkg_ref} /* XCLocalSwiftPackageReference \"{package_path}\" */ = {{\n"
                           f"\t\t\tisa = XCLocalSwiftPackageReference;\n\t\t\trelativePath = {package_path};\n\t\t}};\n")
    text = _insert_section(text, "XCSwiftPackageProductDependency",
                           f"\t\t{prod_dep} /* {product} */ = {{\n\t\t\tisa = XCSwiftPackageProductDependency;\n"
                           f"\t\t\tproductName = {product};\n\t\t}};\n")
    text = _insert_section(text, "PBXBuildFile",
                           f"\t\t{build_file} /* {product} in Frameworks */ = {{isa = PBXBuildFile; productRef = {prod_dep} /* {product} */; }};\n")
    text = _append_to_list(text, project_id, "packageReferences", f"{pkg_ref} /* XCLocalSwiftPackageReference \"{package_path}\" */")
    text = _append_to_list(text, target_id, "packageProductDependencies", f"{prod_dep} /* {product} */")
    if frameworks_id:
        text = _append_to_list(text, frameworks_id, "files", f"{build_file} /* {product} in Frameworks */")
    pbxproj.write_text(text)
    return True
