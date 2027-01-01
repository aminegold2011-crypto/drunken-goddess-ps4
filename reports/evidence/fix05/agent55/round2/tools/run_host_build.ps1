$ErrorActionPreference = 'Stop'
$src = 'C:/dgps4-a55/repo'
$bld = 'C:/dgps4-a55/work/fix05_r2_build'
$libs = 'C:/dgps4-a55/work/fix05_libs'
if (Test-Path $bld) { Remove-Item -Recurse -Force $bld }
$argsList = @(
  '-S', $src, '-B', $bld, '-G', 'Ninja',
  '-DCMAKE_BUILD_TYPE=Release',
  '-DCMAKE_C_COMPILER=C:/mingw64/bin/gcc.exe',
  '-DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe',
  '-DDG_BUILD_TESTS=ON',
  '-DDG_VIDEO_ENABLE_OPENH264=ON',
  '-DDG_VIDEO_ENABLE_AAC=ON',
  '-DDG_VIDEO_ENABLE_FFMPEG=OFF',
  "-DDG_OPENH264_INCLUDE_DIR=$libs/openh264-652bdb7719f30b52b08e506645a7322ff1b2cc6f/codec/api/wels",
  "-DDG_OPENH264_LIBRARY=$libs/host_openh264/libdg_openh264.a",
  "-DDG_AAC_INCLUDE_DIR=$libs/fdk-aac-2.0.3/libAACdec/include",
  "-DDG_AAC_LIBRARY=$libs/host_aac/libdg_aac.a"
)
& cmake @argsList
if ($LASTEXITCODE -ne 0) { Write-Host "CONFIGURE_FAILED rc=$LASTEXITCODE"; exit $LASTEXITCODE }
cmake --build $bld --target dg_video_tests dg_runtime_tests dg_movie_audio_tests dg_movie_audio_source_tests dg_movie_audio_runtime_tests dg_movie_audio_playback_tests dg_mp4_movie_audio_source_tests dg_ps4_boot_logo_video_tests dg_ps4_boot_logo_present_tests dg_ps4_video_presentation_tests dg_video_ps4_tests
Write-Host "HOST_BUILD_RC=$LASTEXITCODE"
exit $LASTEXITCODE
