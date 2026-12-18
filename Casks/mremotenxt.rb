# Reviewed upstream release; preserve quarantine and normal Gatekeeper checks.
cask "mremotenxt" do
  version "0.10.0-beta"
  sha256 "998bd8a71e9c3b94afb6d4f79fe5011234b12cd874a3858b370e2ed9c48a309b"

  url "https://github.com/cremenescu/mRemoteNXT/releases/download/v#{version}/mRemoteNXT-v#{version}.dmg",
      verified: "github.com/cremenescu/mRemoteNXT/"
  name "mRemoteNXT"
  desc "Tabbed multi-protocol remote connection manager"
  homepage "https://cremenescu.ro/en/mremotenxt/"

  depends_on arch: :arm64
  depends_on macos: :sonoma

  app "mRemoteNXT.app"

  caveats <<~EOS
    This is a reviewed beta release. Test using a private copy of confCons.xml.
    Connection import and live RDP/SSH/VNC behavior need target-Mac verification.
  EOS
end
