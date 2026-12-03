import { Link } from "react-router-dom";
import { Title } from "../components/ui";

export function NotFoundPage() {
  return (
    <div>
      <Title>Page not found</Title>
      <p className="wo-caption">
        The page you requested does not exist.{" "}
        <Link to="/status">Return to the Status page.</Link>
      </p>
    </div>
  );
}
