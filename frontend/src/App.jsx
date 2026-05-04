import { BrowserRouter as Router, Routes, Route } from 'react-router-dom';
import Navbar from './components/Navbar';
import ChatWidget from './components/ChatWidget';
import MapView from './views/MapView';
import ProfileView from './views/ProfileView';
import CommunityView from './views/CommunityView';
import DigitalTwin3DView from './views/DigitalTwin3DView';

function App() {
  return (
    <Router>
      <div className="min-h-screen bg-slate-50 flex flex-col">
        <Navbar />
        <main className="flex-1 pt-16 flex flex-col">
          <Routes>
            <Route path="/" element={<MapView />} />
            <Route path="/3d-view" element={<DigitalTwin3DView />} />
            <Route path="/profile" element={<ProfileView />} />
            <Route path="/community" element={<CommunityView />} />
          </Routes>
        </main>
      </div>
      <ChatWidget />
    </Router>
  );
}

export default App;
