import NotStated from './NotStated.jsx';

export default function AtsPill({ ats }) {
  return ats ? <span className="pill ats-pill" data-ats={ats}>{ats}</span> : <NotStated compact />;
}
